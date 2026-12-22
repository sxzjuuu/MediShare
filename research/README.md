# Research artifacts

The fixtures directory contains synthetic medicine label images and explicit ground truth. The results directory contains measured CSV and JSON data. The allocation chart is exported from the benchmark output. See [research methodology](../docs/RESEARCH_METHODOLOGY.md) for controls and limitations.

Run `python -m app.research all` from the backend environment to regenerate the measured runs. Use `python -m app.research fixtures` only to regenerate the image dataset. Use the committed fixtures for comparisons across hosts.
