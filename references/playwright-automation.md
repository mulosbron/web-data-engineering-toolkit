# Playwright automation

Use a browser when the data or the behavior exists only after rendering. Start with `python scripts/browser_check.py page <url>` to see the status, errors and JSON endpoints.

## Locators

Prefer what a user perceives:

```javascript
await page.getByRole('button', { name: 'Search' }).click();
await page.getByLabel('City').fill('Ankara');
await page.getByTestId('result-card').first().waitFor();
```

Locators find the element again at each use and wait until it can be acted on. Old element handles do neither.

## Waiting

| Instead of | Use |
|---|---|
| `waitForTimeout(3000)` | `locator.waitFor()` for the content you need |
| `waitForLoadState('networkidle')` | `page.waitForResponse(r => r.url().includes('/api/search') && r.ok())` |
| A sleep after a click | Start waiting first, then click: `Promise.all([wait, click])` |
| A check for existence | `expect(locator).toHaveCount(n)` in tests |

## Read data

- Catch the JSON response instead of parsing the rendered page when both hold the same data.
- Read a list in one call with `locator.evaluateAll(cards => cards.map(...))`. A round trip per field is slow and can mix two states of the page.
- For infinite scroll, scroll the last item into view, wait for the count to grow, and stop at your limit or when the count stays the same twice.

## Isolation and speed

- Use one browser and a fresh context for each independent job. Contexts separate cookies and storage.
- Close contexts in `finally`. Leaked pages are the usual cause of growing memory.
- Block images, fonts and video when you need only text: `context.route('**/*.{png,jpg,webp,woff2,mp4}', r => r.abort())`.
- Two to five parallel pages are a sensible start on one machine.

## Frames, popups, downloads and dialogs

- Frames: `page.frameLocator('iframe[title="Payment"]')`.
- Popups and downloads: start `page.waitForEvent('popup')` or `'download'` before the click.
- Dialogs: register `page.on('dialog', ...)` first, otherwise Playwright dismisses them.
- Shadow DOM: locators pass through open roots. XPath does not.

## Login and sessions

Work on sites where you have an account and the terms allow automation. Let the person sign in to a visible browser window, then save the session with `context.storageState({ path })`. Treat this file as a password: keep it out of git and logs, and delete it when the job ends. Scripts in this toolkit never type passwords.

## Cookie banners

Choose the rejecting option. `--reject-cookies` in `browser_check.py` presses only a button that rejects or allows necessary cookies. Accepting on behalf of the user needs their decision.

## Forms and other actions

Filling a form can send a message, place an order or create an account. Run such flows against a test environment, or stop before the final step and ask.

## Check your own application

- Find the running server: `python scripts/browser_check.py servers`.
- Take screenshots at several widths: `python scripts/browser_check.py page http://localhost:3000 --viewports desktop,tablet,mobile --out-dir shots`.
- Read console errors and failed requests before looking at pixels.
- Record a trace for flaky flows: `context.tracing.start({ screenshots: true, snapshots: true })`, then open it with `npx playwright show-trace trace.zip`.

## Common problems

| Symptom | Cause | Fix |
|---|---|---|
| Works headed, fails headless | Different viewport or a lazy layout | Set the viewport explicitly |
| Element is detached | Reading during a re-render | Use locators, wait for the final state |
| Timeout in CI only | A missing font, slow machine or missing dependency | `npx playwright install --with-deps chromium`, and a trace |
| The same test passes and fails | Shared state or a fixed sleep | A fresh context and an event-based wait |
| A challenge page | The site refuses automation | Stop, see [access-and-compliance](access-and-compliance.md) |

Do not disable the browser sandbox to make a container work. Run as a user without root rights, or use the official Playwright image with its recommended security profile.
