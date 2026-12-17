// Temporary Playwright config for one QA run. Copy it beside the project's own
// config, fix the import path below, and pass it with --config. Delete it when
// the run ends. Never commit it, and never edit the project's own config.
import { defineConfig } from '@playwright/test';
import base from './playwright.config';

type Use = NonNullable<typeof base.use>;

// Playwright shrinks a video to fit 800 by 800 unless a size is given.
// The reviewer checks small UI detail, so record at the full screen size.
const recorded = (use: Use = {}): Use => ({
  ...use,
  video: { mode: 'on', size: use.viewport ?? base.use?.viewport ?? { width: 1280, height: 720 } },
});

export default defineConfig(base, {
  use: recorded(base.use),
  projects: base.projects?.map(project => ({ ...project, use: recorded(project.use) })),
});
