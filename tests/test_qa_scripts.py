"""The qa skill's helper scripts: E2E proof collection, the QA-mode suite choice, and the review recording."""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

# Importing a script writes __pycache__ beside it, and the mirror check treats that as drift.
sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[1]
COLLECT = ROOT / "skills/qa/scripts/collect_e2e_evidence.py"
SCAN = ROOT / "skills/qa/scripts/regression_scan.py"
REVIEW = ROOT / "skills/qa/scripts/review_recording.py"

_spec = importlib.util.spec_from_file_location("review_recording", REVIEW)
review_recording = importlib.util.module_from_spec(_spec)
sys.modules["review_recording"] = review_recording
_spec.loader.exec_module(review_recording)


def attachment(path: Path, name: str, content_type: str) -> dict:
    path.write_bytes(b"x")
    return {"name": name, "contentType": content_type, "path": str(path)}


def result(status: str, attachments: list, errors: list | None = None, annotations: list | None = None) -> dict:
    # Same fields a real Playwright 1.60 JSON report carries per result.
    return {"status": status, "retry": 0, "attachments": attachments, "errors": errors or [], "annotations": annotations or []}


def spec(title: str, file: str, project: str, results: list) -> dict:
    return {"title": title, "file": file, "line": 1, "tests": [{"projectName": project, "results": results, "annotations": []}]}


def run_collect(tmp_path: Path, report: dict, *arguments: str) -> dict:
    report_path = tmp_path / "report.json"
    report_path.write_text(json.dumps(report))
    output = subprocess.run(
        [sys.executable, str(COLLECT), "--report", str(report_path), "--dest", str(tmp_path / "shots"), "--check", "QP1", *arguments],
        capture_output=True, text=True, check=True,
    ).stdout
    return json.loads(output)


def test_collect_copies_each_tests_proof_and_explains_gaps(tmp_path):
    src = tmp_path / "test-results"
    src.mkdir()
    report = {"suites": [
        {"title": "auth.setup.ts", "specs": [spec("log in", "auth.setup.ts", "setup", [
            result("passed", [attachment(src / "setup.webm", "qa-video", "video/webm")])])]},
        {"title": "smoke.spec.ts", "specs": [], "suites": [{"title": "Smoke", "specs": [
            spec("page loads", "smoke.spec.ts", "chromium", [
                result("passed", [attachment(src / "a.webm", "qa-video", "video/webm")])]),
            spec("health API", "smoke.spec.ts", "chromium", [result("passed", [])]),
            spec("save fails", "smoke.spec.ts", "chromium", [
                result("failed", [attachment(src / "b.png", "screenshot", "image/png")],
                       errors=[{"message": "\x1b[31mExpected 200\x1b[0m, got 500\nstack"}])]),
            spec("retried", "smoke.spec.ts", "chromium", [
                result("failed", []),
                result("passed", [], annotations=[{"type": "qa-video-missing", "description": "page closed"}])]),
        ]}]},
    ]}

    manifest = run_collect(tmp_path, report, "--api-only", "QP1-2")
    by_id = {t["id"]: t for t in manifest["tests"]}

    assert manifest["summary"] == {"tests": 4, "passed": 2, "failed": 1, "skipped": 0, "flaky": 1, "needs_evidence": 0, "with_video": 1, "without_proof": 1}
    assert by_id["QP1-setup"]["setup"] is True
    assert by_id["QP1-1"]["proof"] == "video"
    assert Path(by_id["QP1-1"]["evidence"][0]["file"]).is_file()
    assert by_id["QP1-1"]["path"] == "smoke.spec.ts › Smoke › page loads"
    assert by_id["QP1-2"]["proof"] == "pass line"
    assert "API-only confirmed" in by_id["QP1-2"]["note"]
    assert by_id["QP1-2"]["qa_status"] == "passed"
    assert by_id["QP1-3"]["proof"] == "screenshot"
    assert by_id["QP1-3"]["note"] == "Expected 200, got 500"
    assert by_id["QP1-4"]["flaky"] is True
    assert "video lost: page closed" in by_id["QP1-4"]["note"]
    assert (tmp_path / "shots" / "qp1-manifest.json").is_file()


def test_collect_reports_an_unreadable_report(tmp_path):
    completed = subprocess.run(
        [sys.executable, str(COLLECT), "--report", str(tmp_path / "missing.json"), "--dest", str(tmp_path), "--check", "QP1"],
        capture_output=True, text=True,
    )
    assert completed.returncode == 1
    assert "cannot read report" in completed.stdout


def test_collect_does_not_invent_api_only_proof_for_a_pass_without_video(tmp_path):
    report = {"suites": [{"title": "ui.spec.ts", "specs": [
        spec("save a profile", "ui.spec.ts", "chromium", [result("passed", [])]),
    ]}]}

    manifest = run_collect(tmp_path, report)
    check = manifest["tests"][0]

    assert check["status"] == "passed", "Keep the runner result separate from QA verification"
    assert check["proof"] == "none", "Missing video does not prove the test opened no page"
    assert check["qa_status"] == "needs_evidence"
    assert manifest["summary"]["passed"] == 0
    assert manifest["summary"]["needs_evidence"] == 1


@pytest.mark.parametrize("evidence_kind", ["screenshot", "missing_video", "empty_video", "lost_video"])
def test_collect_keeps_recording_gaps_unverified(tmp_path, evidence_kind):
    attachments = []
    annotations = []
    if evidence_kind == "screenshot":
        attachments = [attachment(tmp_path / "screen.png", "screenshot", "image/png")]
    if evidence_kind in {"missing_video", "empty_video"}:
        path = tmp_path / "video.webm"
        attachments = [{"name": "video", "contentType": "video/webm", "path": str(path)}]
        if evidence_kind == "empty_video":
            path.touch()
    if evidence_kind == "lost_video":
        annotations = [{"type": "qa-video-missing", "description": "recording failed"}]
    report = {"suites": [{"title": "ui.spec.ts", "specs": [
        spec("save", "ui.spec.ts", "chromium", [result("passed", attachments, annotations=annotations)]),
    ]}]}

    # A claimed API-only exception cannot hide explicit evidence of a browser test.
    manifest = run_collect(tmp_path, report, "--api-only", "QP1-1")

    assert manifest["tests"][0]["qa_status"] == "needs_evidence"
    assert manifest["summary"]["passed"] == 0
    assert manifest["summary"]["needs_evidence"] == 1


def test_collect_preserves_recordings_from_failed_attempts_and_retries(tmp_path):
    first = attachment(tmp_path / "failed.webm", "video", "video/webm")
    last = attachment(tmp_path / "passed.webm", "video", "video/webm")
    Path(first["path"]).write_bytes(b"failed attempt")
    Path(last["path"]).write_bytes(b"successful retry")
    report = {"suites": [{"title": "ui.spec.ts", "specs": [
        spec("save", "ui.spec.ts", "chromium", [result("failed", [first]), result("passed", [last])]),
    ]}]}

    manifest = run_collect(tmp_path, report)
    check = manifest["tests"][0]

    assert check["qa_status"] == "flaky"
    assert manifest["summary"]["passed"] == 0
    assert manifest["summary"]["flaky"] == 1
    assert [item["attempt"] for item in check["evidence"]] == [1, 2]
    assert [Path(item["file"]).read_bytes() for item in check["evidence"]] == [b"failed attempt", b"successful retry"]
    assert [item["status"] for item in check["evidence"]] == ["failed", "passed"]


def test_collect_does_not_use_an_earlier_recording_as_final_attempt_proof(tmp_path):
    video = attachment(tmp_path / "failed.webm", "video", "video/webm")
    report = {"suites": [{"title": "ui.spec.ts", "specs": [
        spec("save", "ui.spec.ts", "chromium", [result("failed", [video]), result("passed", [])]),
    ]}]}

    check = run_collect(tmp_path, report)["tests"][0]

    assert check["qa_status"] == "flaky"
    assert check["proof"] == "none"
    assert "recording missing" in check["note"]
    assert len(check["evidence"]) == 1


@pytest.mark.parametrize("gap", ["missing_attachment", "lost_annotation"])
def test_collect_does_not_pass_a_test_with_only_some_page_recordings(tmp_path, gap):
    attachments = [attachment(tmp_path / "main.webm", "video", "video/webm")]
    annotations = []
    if gap == "missing_attachment":
        attachments.append({"name": "video", "contentType": "video/webm", "path": str(tmp_path / "popup.webm")})
    else:
        annotations = [{"type": "qa-video-missing", "description": "popup recording lost"}]
    report = {"suites": [{"title": "ui.spec.ts", "specs": [
        spec("pay in popup", "ui.spec.ts", "chromium", [result("passed", attachments, annotations=annotations)]),
    ]}]}

    manifest = run_collect(tmp_path, report)

    assert manifest["tests"][0]["qa_status"] == "needs_evidence"
    assert len(manifest["tests"][0]["evidence"]) == 1, "Retain the recording that was saved"
    assert manifest["summary"]["passed"] == 0


@pytest.mark.parametrize("status, qa_status", [
    ("failed", "failed"), ("timedOut", "failed"), ("interrupted", "failed"), ("skipped", "not_tested"),
])
def test_collect_preserves_nonpassing_results_even_with_video(tmp_path, status, qa_status):
    video = attachment(tmp_path / "video.webm", "video", "video/webm")
    report = {"suites": [{"title": "ui.spec.ts", "specs": [
        spec("save", "ui.spec.ts", "chromium", [result(status, [video])]),
    ]}]}

    manifest = run_collect(tmp_path, report)

    assert manifest["tests"][0]["qa_status"] == qa_status
    assert manifest["summary"]["passed"] == 0


def collect_batch(tmp_path: Path, report: dict, batch: str) -> subprocess.CompletedProcess:
    report_path = tmp_path / "report.json"
    report_path.write_text(json.dumps(report))
    return subprocess.run(
        [sys.executable, str(COLLECT), "--report", str(report_path), "--dest", str(tmp_path / "shots"), "--batch", batch],
        capture_output=True, text=True,
    )


def test_collect_splits_one_batch_report_into_one_manifest_per_flow(tmp_path):
    src = tmp_path / "test-results"
    src.mkdir()

    def video(name: str) -> dict:
        return attachment(src / name, "qa-video", "video/webm")

    report = {"suites": [
        {"title": "auth.setup.ts", "specs": [spec("log in", "e2e/tests/auth.setup.ts", "setup", [result("passed", [])])]},
        {"title": "qa-QA1-create.spec.ts", "specs": [
            spec("QA1: create a schedule", "e2e/tests/qa-QA1-create.spec.ts", "chromium-authenticated", [result("passed", [video("a.webm")])])]},
        {"title": "qa-QA10-read-only.spec.ts", "specs": [
            spec("QA10: wide screen", "e2e/tests/qa-QA10-read-only.spec.ts", "chromium-authenticated", [result("passed", [video("b.webm")])]),
            spec("QA10: narrow screen", "e2e/tests/qa-QA10-read-only.spec.ts", "chromium-authenticated", [result("passed", [video("c.webm")])])]},
        {"title": "qa-QR2-list.member.spec.ts", "specs": [
            spec("QR2: list still works", "e2e/tests/qa-QR2-list.member.spec.ts", "chromium-member", [
                result("failed", [attachment(src / "d.png", "screenshot", "image/png")], errors=[{"message": "row missing"}])])]},
        {"title": "smoke.spec.ts", "specs": [spec("page loads", "e2e/tests/smoke.spec.ts", "chromium-authenticated", [result("passed", [video("e.webm")])])]},
    ]}

    batch = json.loads(collect_batch(tmp_path, report, "batch1").stdout)
    shots = tmp_path / "shots"

    assert sorted(batch["checks"]) == ["QA1", "QA10", "QR2"]
    assert [t["id"] for t in batch["checks"]["QA10"]["tests"]] == ["QA10-1", "QA10-2"]
    assert batch["checks"]["QA1"]["summary"]["passed"] == 1
    assert batch["checks"]["QR2"]["summary"] == {
        "tests": 1, "passed": 0, "failed": 1, "skipped": 0, "flaky": 0, "needs_evidence": 0, "with_video": 0, "without_proof": 0}
    assert batch["checks"]["QR2"]["tests"][0]["note"] == "row missing"
    assert Path(batch["checks"]["QA1"]["tests"][0]["evidence"][0]["file"]).name.startswith("qa1-1-")
    assert [t["id"] for t in batch["setup"]] == ["batch1-setup"]
    assert [t["file"] for t in batch["unmatched"]] == ["e2e/tests/smoke.spec.ts"]
    assert batch["summary"]["tests"] == 5
    for check in ("QA1", "QA10", "QR2"):
        saved = json.loads((shots / f"{check.lower()}-manifest.json").read_text())
        assert saved == batch["checks"][check]
        assert saved["batch"] == "batch1"
    assert json.loads((shots / "batch1-manifest.json").read_text()) == batch


def test_collect_refuses_a_batch_named_like_one_of_its_flows(tmp_path):
    report = {"suites": [{"title": "qa-QA1-create.spec.ts", "specs": [
        spec("QA1: create", "e2e/tests/qa-QA1-create.spec.ts", "chromium", [result("passed", [])])]}]}

    run = collect_batch(tmp_path, report, "qa1")

    assert run.returncode == 1
    assert "QA1" in json.loads(run.stdout)["error"]
    assert not (tmp_path / "shots" / "qa1-manifest.json").exists()


def test_collect_reads_the_console_errors_a_flow_test_attached(tmp_path):
    import base64

    def console(lines: object) -> dict:
        return {"name": "console-errors", "contentType": "application/json", "body": base64.b64encode(json.dumps(lines).encode()).decode()}

    saved = tmp_path / "console.json"
    saved.write_text(json.dumps(["TypeError: x is undefined"]))
    report = {"suites": [{"title": "flows", "specs": [
        spec("clean", "e2e/tests/qa-QA1-a.spec.ts", "chromium", [result("passed", [console([])])]),
        spec("noisy", "e2e/tests/qa-QA2-b.spec.ts", "chromium", [result("passed", [console(["Failed to load /api/x: 500", {"text": "boom"}])])]),
        spec("from a file", "e2e/tests/qa-QA3-c.spec.ts", "chromium", [
            result("passed", [{"name": "console-errors", "contentType": "application/json", "path": str(saved)}])]),
        spec("not captured", "e2e/tests/qa-QA4-d.spec.ts", "chromium", [result("passed", [])]),
    ]}]}

    checks = json.loads(collect_batch(tmp_path, report, "batch1").stdout)["checks"]

    assert checks["QA1"]["tests"][0]["console_errors"] == []
    assert checks["QA2"]["tests"][0]["console_errors"] == ["Failed to load /api/x: 500", '{"text": "boom"}']
    assert checks["QA3"]["tests"][0]["console_errors"] == ["TypeError: x is undefined"]
    assert checks["QA4"]["tests"][0]["console_errors"] is None


def scan_suites(project: Path, scripts: dict) -> list:
    (project / "package.json").write_text(json.dumps({"scripts": scripts}))
    subprocess.run(["git", "add", "-A"], cwd=project, check=True)
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "init"], cwd=project, check=True)
    output = subprocess.run([sys.executable, str(SCAN), "--base", "HEAD"], cwd=project, capture_output=True, text=True, check=True).stdout
    return json.loads(output)["e2e_suites"]


def test_scan_prefers_the_qa_mode_suite(temp_project):
    suites = scan_suites(temp_project, {
        "e2e": "playwright test",
        "e2e:qa": "E2E_QA_MODE=1 playwright test",
        "e2e:staging": "E2E_TARGET_ENV=staging playwright test",
    })
    primary = [s["script"] for s in suites if s["primary"]]
    assert primary == ["e2e:qa"]


def test_scan_keeps_the_plain_suite_without_a_qa_mode(temp_project):
    suites = scan_suites(temp_project, {"e2e": "playwright test", "e2e:ui": "playwright test --ui"})
    assert [s["script"] for s in suites if s["primary"]] == ["e2e"]
    assert all(not s["qa_mode"] for s in suites)


# --- review_recording: one video joined from the run's clips -----------------------------

needs_video_tools = pytest.mark.skipif(
    shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None or importlib.util.find_spec("PIL") is None,
    reason="ffmpeg and Pillow are needed",
)


def flow(**fields):
    return {"id": "QA1", "name": "Search a word", "result": "Passed", "reason": "ok", "clip": None, **fields}


def write_manifest(folder: Path, flows: list, **top) -> Path:
    path = folder / "review-manifest.json"
    path.write_text(json.dumps({"title": "Search, PR #7", "commit": "abc1234", "ticket": "ABC-1", "verdict": "Not ready", "flows": flows, **top}))
    return path


def bad_manifest(tmp_path, flows, match):
    with pytest.raises(review_recording.Fail) as error:
        review_recording.load_manifest(write_manifest(tmp_path, flows))
    assert error.value.code == review_recording.EXIT_MANIFEST
    assert match in str(error.value)


def test_a_passed_browser_flow_without_a_clip_is_refused(tmp_path):
    bad_manifest(tmp_path, [flow()], "A pass needs a recording")


@pytest.mark.parametrize("kind", ["command", "person"])
def test_a_passed_command_or_person_check_may_have_no_clip(tmp_path, kind):
    review_recording.load_manifest(write_manifest(tmp_path, [flow(id="QP1", kind=kind)]))


def test_an_unknown_kind_is_refused(tmp_path):
    bad_manifest(tmp_path, [flow(kind="robot")], "kind must be")


def test_manifest_rules_for_reason_result_clip_and_ids(tmp_path):
    bad_manifest(tmp_path, [flow(result="Not done", reason="")], "needs a reason")
    bad_manifest(tmp_path, [flow(result="Flaky")], "result must be one of")
    bad_manifest(tmp_path, [flow(result="Failed", clip="gone.webm")], "missing or empty")
    bad_manifest(tmp_path, [flow(result="Not done", reason="x"), flow(result="Not done", reason="y")], "appears twice")
    bad_manifest(tmp_path, [], "at least one flow")
    (tmp_path / "empty.webm").write_bytes(b"")
    bad_manifest(tmp_path, [flow(result="Failed", clip="empty.webm")], "missing or empty")


def test_cards_show_counts_and_say_when_a_pass_is_from_an_earlier_commit_or_a_person():
    manifest = {"title": "T", "commit": "abc1234", "ticket": "ABC-1", "verdict": "Ready", "flows": [
        flow(), flow(id="QA2", result="Failed", commit="old9999"),
        flow(id="QA3", result="Not done", reason="no data"), flow(id="QA4", kind="person")]}
    opening = [text for text, _, _ in review_recording.card_lines(manifest, None)]
    assert "2 passed, 1 failed, 1 not done" in opening
    earlier = [text for text, _, _ in review_recording.card_lines(manifest, 1)]
    assert "Tested earlier, on commit old9999" in earlier
    assert not any("Tested earlier" in text for text, _, _ in review_recording.card_lines(manifest, 0))
    person = [text for text, _, _ in review_recording.card_lines(manifest, 3)]
    assert "Checked by a person. No video." in person


def make_clip(path: Path, seconds: int, size: str) -> None:
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"testsrc=duration={seconds}:size={size}:rate=25", "-c:v", "libvpx", str(path)],
        check=True,
    )


def frame_at(video: Path, seconds: float, out: Path):
    from PIL import Image
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(seconds), "-i", str(video), "-frames:v", "1", str(out)], check=True)
    return Image.open(out).convert("RGB")


@needs_video_tools
def test_recording_joins_cards_and_clips_in_order_with_real_footage(tmp_path):
    make_clip(tmp_path / "a.webm", 2, "320x240")
    make_clip(tmp_path / "b.webm", 1, "640x360")
    flows = [
        flow(id="QA1", name="First", clip="a.webm"),
        flow(id="QA2", name="Second", result="Failed", reason="Saw the wrong thing", clip="b.webm"),
        flow(id="QA3", name="Third", result="Not done", reason="need data"),
        flow(id="QP1", name="Tests", kind="command", reason="3 of 3"),
    ]
    out = tmp_path / "out" / "review.mp4"
    done = subprocess.run([sys.executable, "-B", str(REVIEW), str(write_manifest(tmp_path, flows)), "--out", str(out)], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    result = json.loads(done.stdout)
    assert (result["passed"], result["failed"], result["not_done"]) == (2, 1, 1)
    assert abs(result["seconds"] - (4 + 4 * 3 + 2 + 1)) < 1.0
    assert not list(out.parent.glob(".*partial*"))

    opening = frame_at(out, 1, tmp_path / "f1.png")
    assert opening.getextrema()[0][1] > 200, "the opening card has bright text"
    footage = frame_at(out, 4 + 3 + 0.5, tmp_path / "f2.png")
    assert len(footage.getcolors(maxcolors=100000)) > 50, "the clip frame is real picture content, not a flat card"
    no_clip_card = frame_at(out, 4 + 3 + 2 + 3 + 1 + 1.5, tmp_path / "f3.png")
    assert no_clip_card.getextrema()[0][1] > 120, "the Not done card has text"


@needs_video_tools
def test_a_bad_manifest_makes_no_video(tmp_path):
    out = tmp_path / "review.mp4"
    done = subprocess.run([sys.executable, "-B", str(REVIEW), str(write_manifest(tmp_path, [flow()])), "--out", str(out)], capture_output=True, text=True)
    assert done.returncode == review_recording.EXIT_MANIFEST
    assert "A pass needs a recording" in done.stderr
    assert not out.exists()


def run_qa_shot(folder: Path, test_body: str) -> None:
    """Runs one Playwright test that calls qaShot, with its files saved in `folder`."""
    cli = subprocess.run(
        ["node", "-p", "require.resolve('@playwright/test/cli')"], cwd=ROOT, capture_output=True, text=True,
    )
    if cli.returncode:
        pytest.skip("@playwright/test is needed")
    env = {**os.environ, "NODE_PATH": str(Path(cli.stdout.strip()).parents[2])}
    shutil.copy(ROOT / "skills/qa/examples/qa-shot.ts", folder)
    (folder / "shot.spec.ts").write_text(
        "import { test, expect } from '@playwright/test';\nimport { qaShot } from './qa-shot';\n" + test_body
    )
    subprocess.run(["node", cli.stdout.strip(), "test", "--reporter=list"], cwd=folder, env=env, check=True, timeout=60)


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is needed")
def test_qa_shot_does_not_save_the_password(tmp_path):
    run_qa_shot(tmp_path, """
test('the password remains usable after a screenshot', async ({ page }) => {
  await page.setContent('<label for="pw">Password</label><input id="pw" type="password">');
  const password = page.getByLabel('Password');
  await password.fill('qa-test-secret');
  process.env.QA_OUT_DIR = process.cwd();
  await qaShot(page, 'login');
  await expect(password).toHaveValue('qa-test-secret');
});
""")
    boxes = (tmp_path / "login.boxes.json").read_text()
    assert "qa-test-secret" not in boxes
    assert any(part["tag"] == "input" for part in json.loads(boxes)["parts"])
    assert "Password" in boxes
    assert (tmp_path / "login.png").stat().st_size > 0


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is needed")
def test_qa_shot_keeps_the_bar_under_a_long_list(tmp_path):
    # A list of 1,505 rows scrolls inside the page. The rows out of view are not in the
    # picture, so they must not use up the places the bar under the list needs.
    run_qa_shot(tmp_path, """
test('the bar under a long list is in the boxes file', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 720 });
  const rows = Array.from({ length: 1505 }, (_, i) =>
    `<tr><td>Alert ${i}</td><td>Open</td><td><button>Ack</button></td></tr>`).join('');
  await page.setContent(`<body style="margin:0;overflow:hidden">
    <div style="height:100vh;display:flex;flex-direction:column">
      <div style="flex:1;overflow:auto"><table>${rows}</table></div>
      <div role="toolbar"><button>Clear 2 selected</button></div>
    </div></body>`);
  process.env.QA_OUT_DIR = process.cwd();
  await qaShot(page, 'long-list');
});
""")
    parts = json.loads((tmp_path / "long-list.boxes.json").read_text())["parts"]
    assert any(part["text"] == "Clear 2 selected" for part in parts)
    assert all(part["y"] < 720 for part in parts)


# --- mark_bugs.py -----------------------------------------------------------------------------------

MARK = ROOT / "skills/qa/scripts/mark_bugs.py"
PAGE, RED = (244, 243, 238), (214, 48, 49)
needs_pillow = pytest.mark.skipif(importlib.util.find_spec("PIL") is None, reason="Pillow is needed")


def page_shot(folder: Path, size: tuple[int, int], parts: list[dict], scale: int = 1) -> None:
    """What qaShot leaves: the picture of the page and the place of each part."""
    from PIL import Image
    Image.new("RGB", size, PAGE).save(folder / "QA1-2-saved.png")
    numbered = [{"n": index, "tag": "p", "role": None, "text": "Saved", **part} for index, part in enumerate(parts)]
    (folder / "QA1-2-saved.boxes.json").write_text(json.dumps({"scale": scale, "parts": numbered}))


def run_mark(run: Path, bugs: list[dict]) -> subprocess.CompletedProcess:
    draft = run / "draft.json"
    draft.write_text(json.dumps({"bugs": bugs}))
    return subprocess.run([sys.executable, "-B", str(MARK), "--run", str(run), "--draft", str(draft)], capture_output=True, text=True)


def marked(run: Path, number: int = 1):
    from PIL import Image
    return Image.open(run / f"bug-{number}.png").convert("RGB")


def red_rows(image, left: int, right: int) -> list[int]:
    return [y for y in range(image.height) if any(image.getpixel((x, y)) == RED for x in range(left, right))]


@needs_pillow
@pytest.mark.parametrize("scale", [1, 2])
def test_the_box_is_drawn_around_the_part_the_boxes_file_names(tmp_path, scale):
    page_shot(tmp_path, (400 * scale, 300 * scale), [{"x": 0, "y": 0, "width": 400, "height": 300},
                                                     {"x": 100, "y": 120, "width": 80, "height": 40}], scale)

    done = run_mark(tmp_path, [{"number": 1, "screenshot": "QA1-2-saved.png", "box": 1}])

    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == str(tmp_path.resolve() / "bug-1.png")
    image = marked(tmp_path)
    assert image.size == (400 * scale, 300 * scale)
    assert image.getpixel((94 * scale, 140 * scale)) == RED, "the left line sits just outside the part"
    assert image.getpixel((186 * scale - 1, 140 * scale)) == RED, "and so does the right line"
    assert image.getpixel((140 * scale, 140 * scale)) == PAGE, "the part itself stays as it was"
    assert image.getpixel((300 * scale, 250 * scale)) == PAGE, "nothing is drawn far from the part"
    assert min(red_rows(image, 94 * scale, 186 * scale)) < 110 * scale, "the label sits on top of the box"


@needs_pillow
def test_the_label_goes_under_a_box_at_the_top_so_it_never_covers_the_bug(tmp_path):
    page_shot(tmp_path, (400, 300), [{"x": 100, "y": 0, "width": 80, "height": 40}])

    assert run_mark(tmp_path, [{"number": 1, "screenshot": "QA1-2-saved.png", "box": 0}]).returncode == 0

    image = marked(tmp_path)
    assert image.getpixel((140, 20)) == PAGE
    assert max(red_rows(image, 94, 186)) > 55, "the label is under the box"


@needs_pillow
def test_a_tall_page_is_cut_to_the_screen_around_the_box(tmp_path):
    page_shot(tmp_path, (400, 3000), [{"x": 100, "y": 2000, "width": 80, "height": 40}])

    assert run_mark(tmp_path, [{"number": 1, "screenshot": "QA1-2-saved.png", "box": 0}]).returncode == 0

    image = marked(tmp_path)
    assert image.size == (400, 720)
    rows = red_rows(image, 94, 186)
    assert rows and 250 < min(rows) and max(rows) < 470, "the box is in the middle of the cut picture"


@needs_pillow
def test_each_bug_gets_its_own_picture_and_a_bug_without_a_box_gets_none(tmp_path):
    page_shot(tmp_path, (400, 300), [{"x": 100, "y": 120, "width": 80, "height": 40}])

    done = run_mark(tmp_path, [
        {"number": 1, "screenshot": "QA1-2-saved.png", "box": 0},
        {"number": 2, "title": "Two unit tests fail"},
        {"number": 3, "screenshot": "QA1-2-saved.png", "box": 0},
    ])

    assert done.returncode == 0, done.stderr
    assert sorted(path.name for path in tmp_path.glob("bug-*.png")) == ["bug-1.png", "bug-3.png"]


@needs_pillow
@pytest.mark.parametrize("bug, problem", [
    ({"number": 1, "screenshot": "QA1-2-saved.png", "box": 7}, "box must be the `n` of one part"),
    ({"number": 1, "screenshot": "QA1-2-saved.png", "box": "the message"}, "box must be the `n` of one part"),
    ({"number": 1, "screenshot": "plain.png", "box": 0}, "Take the screenshot with qaShot"),
    ({"number": "one", "screenshot": "QA1-2-saved.png", "box": 0}, "needs a whole number"),
])
def test_a_box_that_cannot_be_found_draws_nothing(tmp_path, bug, problem):
    page_shot(tmp_path, (400, 300), [{"x": 100, "y": 120, "width": 80, "height": 40}])
    (tmp_path / "plain.png").write_bytes((tmp_path / "QA1-2-saved.png").read_bytes())

    done = run_mark(tmp_path, [bug])

    assert done.returncode == 2
    assert problem in done.stderr
    assert not list(tmp_path.glob("bug-*.png"))
