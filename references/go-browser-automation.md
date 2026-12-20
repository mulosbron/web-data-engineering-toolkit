# Go browser automation

Two libraries cover most needs.

| | playwright-go | go-rod |
|---|---|---|
| Driver | Playwright driver process | Chrome DevTools Protocol directly |
| Browsers | Chromium, Firefox, WebKit | Chromium family |
| Waiting | Locators wait on their own | Elements wait until found, with extra stable and visible waits |
| Choose when | You want Playwright's model or several browsers | You want one Go binary and low-level control |

## playwright-go

```powershell
go get github.com/playwright-community/playwright-go
go run github.com/playwright-community/playwright-go/cmd/playwright install --with-deps chromium
```

Keep the command version equal to the library version in `go.mod`, since the driver must match.

```go
pw, err := playwright.Run()
if err != nil {
	return fmt.Errorf("start playwright: %w", err)
}
defer pw.Stop()
browser, err := pw.Chromium.Launch()
if err != nil {
	return fmt.Errorf("launch: %w", err)
}
defer browser.Close()
page, err := browser.NewPage()
if err != nil {
	return err
}
if _, err = page.Goto("https://example.com", playwright.PageGotoOptions{Timeout: playwright.Float(30000)}); err != nil {
	return err
}
title, err := page.Locator("h1").First().TextContent()
```

## go-rod

```go
ctx, cancel := context.WithTimeout(parent, 45*time.Second)
defer cancel()

path, err := launcher.New().Headless(true).Launch()
if err != nil {
	return err
}
browser := rod.New().ControlURL(path).Context(ctx)
if err := browser.Connect(); err != nil {
	return err
}
defer browser.Close()
page, err := browser.Page(proto.TargetCreateTarget{URL: "https://example.com"})
if err != nil {
	return err
}
heading, err := page.Element("h1") // waits until it exists or the context ends
if err != nil {
	return err
}
text, err := heading.Text()
```

- `Must...` methods panic. They suit experiments and small scripts. Use the versions that return errors in services.
- `page.Has("selector")` checks without waiting. `page.Race()` waits for one of several outcomes, such as results or a "no results" message.
- `page.WaitRequestIdle` and `WaitStable` help when there is no single element to wait for.
- `browser.HijackRequests()` can block images or read JSON responses. Start its router in a goroutine and stop it when done.
- `rod.NewPagePool(n)` reuses a fixed number of pages. Return each page to the pool, also after an error, and reset its state.

## Production habits

- Put a context with a deadline around every job, and stop the browser when the parent context ends.
- Limit parallel pages with a pool or a semaphore. A browser page takes far more memory than a goroutine.
- Log with `slog`: URL, status, duration and record count. Leave out cookies and form values.
- Save a screenshot and the HTML when a job fails, with a retention limit.
- Run containers as a user without root rights, with enough shared memory, instead of turning off the sandbox.
- Close pages with `defer` right after you open them.

Choosing plain `net/http` with an HTML parser is better when the content is already in the response. See [method-selection](method-selection.md).
