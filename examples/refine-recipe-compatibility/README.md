# Check which spaces a Refine trim recipe removes

OxRefine 0.8.3 retained leading and trailing U+00A0 NO-BREAK SPACE with `grel:value.trim()`. OpenRefine 3.10.1 removed them. Both trimmed U+2003 EM SPACE. The replay compares direct CSV and project-archive inputs.

| Input label, with Unicode escapes | OpenRefine | OxRefine |
| --- | --- | --- |
| `\u00a0sample\u00a0` | `sample` | `\u00a0sample\u00a0` |
| `\u2003sample\u2003` | `sample` | `sample` |
| `\u00a0A\u00a0B\u00a0` | `A\u00a0B` | `\u00a0A\u00a0B\u00a0` |

The explicit boundary rule in [the replay](replay.py) names U+0020 SPACE, U+00A0 NO-BREAK SPACE and U+2003 EM SPACE. The two tools agreed on all eight labels with that rule. Both preserved the interior U+00A0 in `A\u00a0B` and kept the IDs `00123` and `123` distinct.

## Run the replay

Use Python 3 and an installed JDK. The fixture ran on macOS arm64 with OpenJDK 26.0.2.1, the [OxRefine 0.8.3 arm64 release](https://github.com/ilyaux/OxRefine/releases/tag/v0.8.3), and the Java distribution from the [OpenRefine 3.10.1 release](https://github.com/OpenRefine/OpenRefine/releases/tag/3.10.1). Download and extract `ox-v0.8.3-aarch64-apple-darwin.tar.gz` and `openrefine-linux-3.10.1.tar.gz` in a disposable directory. Check each archive against the digest on its release page. The OpenRefine release JAR identifies version 3.10.1 even though the headless server reports `3.10-SNAPSHOT [TRUNK]`. See [running the portable OpenRefine distribution on macOS](https://openrefine.org/docs/manual/running#running-openrefines-linux-version-on-a-mac).

From inside the extracted OpenRefine directory, start a separate server with its own temporary workspace. Use the JDK's `java` executable and make sure loopback port 38471 is free.

```sh
workspace="$(mktemp -d)"
java -Xms64m -Xmx512m -Djava.awt.headless=true -Drefine.headless=true \
  -Drefine.display.new.version.notice=false -Drefine.webapp=webapp \
  -Drefine.interface=127.0.0.1 -Drefine.host=127.0.0.1 -Drefine.port=38471 \
  "-Drefine.data_dir=$workspace" \
  -cp 'server/target/lib/*' com.google.refine.Refine
```

After the server is ready, open another terminal in this example directory. Pass the extracted `ox` executable and a new scratch directory to the replay.

```sh
scratch="$(mktemp -d)"
python3 -B replay.py --ox /absolute/path/to/ox --workdir "$scratch"
```

Expect `PASS: U+00A0 trim divergence, common controls, exact IDs and explicit boundary rule`. Inspect `observations.json` in the scratch directory for the decoded output tables. Stop the isolated server with Ctrl+C when finished. The recipe compares only the synthetic rows and operations in the replay. Use the resulting columns to check which normalization rule your workflow needs.
