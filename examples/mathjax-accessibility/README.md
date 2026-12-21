# Check MathJax speech and accessible names in Chromium

This replay renders `x+2` seven ways in MathJax 4.1.3. It reads the generated speech string, the Chromium accessibility tree and the page errors separately. Each fixture starts in a fresh browser context.

| Configuration | DOM speech | Chromium accessibility tree | Page error |
| --- | --- | --- | --- |
| Combined SVG, Explorer on | `x plus 2` | Image named `x plus 2, math` | None |
| Combined SVG, Explorer forced off during startup | `x plus 2` | Two unnamed images | TypeError reading `speech` |
| Combined SVG, only declarative Explorer off | `x plus 2` | Image named `x plus 2, math` | None |
| Combined SVG, Explorer forced off and speech explicitly on | `x plus 2` | Two unnamed images | Same TypeError |
| Combined CHTML, Explorer forced off | `x plus 2` | Paragraph text for the equation | Same TypeError |
| Combined SVG with assistive MathML, speech and braille off | Absent | Structured math | None |
| Uncombined SVG and speech, Explorer omitted | `x plus 2` | Two unnamed images | None |

In the declarative-off fixture, Explorer remained enabled in the initialized document. In the force-off fixtures, a generated speech string remained in the DOM even when the accessibility tree exposed unnamed images. The assistive MathML fixture gave Chromium structured math. The replay examines browser output for one equation. It records no screen-reader output.

## Run the replay

Use Node.js 20 or later and an installed Chromium browser. From this directory, install the pinned packages and set `CHROME` to the browser executable. The replay was tested with Node.js 24.21.0 and Google Chrome 159.0.8154.112 on macOS arm64.

```sh
npm ci --ignore-scripts --no-audit --no-fund
CHROME='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' node probe.cjs
```

After installation, the fixture serves local package files over loopback. It checks for unexpected requests and resource failures. The JSON output lists the observed roles, image names and errors per fixture. A mismatch exits nonzero. Compare `svg-off` with `svg-assistive-mml` and locate the result recorded in each tree.

The replay was prompted by [MathJax issue #3642](https://github.com/mathjax/MathJax/issues/3642). See the [MathJax accessibility components](https://docs.mathjax.org/en/v4.1/web/components/accessibility.html) for component behavior and configuration.
