# Sources and third-party notices

The root MIT license applies to this project's original contributions. It does not establish independent authorship of every line or change the licenses of adapted third-party material, Python, GitHub Actions, or the service provider's applications. Historical line-by-line provenance has not been fully reconstructed; see [the provenance record](docs/PROVENANCE.md).

## Technical references from the original research

This project was developed with help from existing open-source projects. The earlier research discussion establishes the use of the projects below for API and workflow research. The archive does not include their original TypeScript files, shell scripts or npm dependencies. That file inventory does **not** prove that the Python implementation contains no translated or adapted logic; we make no such claim.

| Project | Upstream declaration | Reference used |
| --- | --- | --- |
| [rersozlu/food402](https://github.com/rersozlu/food402) | MIT in [package.json, version 1.2.0](https://github.com/rersozlu/food402/blob/master/package.json) and README; package author `rafiers` | Consumer restaurant search, order history, checkout and payment endpoint research |
| [yusuf-eren/trendyol-yemek-mcp](https://github.com/yusuf-eren/trendyol-yemek-mcp) | ISC in [package.json, version 1.0.6](https://github.com/yusuf-eren/trendyol-yemek-mcp/blob/main/package.json) and README | Discovery filters and restaurant/menu research |

These are upstream license declarations, not a claim that every historical upstream revision was audited. No standalone upstream LICENSE file was recovered in this review. No missing author/year notice has been invented. For existing or future copied/adapted code, identify the source revision where possible, preserve its original copyright and license notices, and record its scope here. Acknowledging a source alone does not replace any required license notice or permission.

MIT and ISC both require retention of their applicable notices when redistributing covered material. See the [MIT text](https://choosealicense.com/licenses/mit/) and [ISC text](https://opensource.org/license/isc). An endpoint reference or a matching protocol field does not by itself establish that a whole implementation was copied.

## CI dependencies

The workflow references these externally executed actions; their implementations are not included in this archive:

- [actions/checkout](https://github.com/actions/checkout/blob/main/LICENSE): MIT; copyright (c) 2018 GitHub, Inc. and contributors.
- [actions/setup-python](https://github.com/actions/setup-python/blob/main/LICENSE): MIT; copyright (c) 2018 GitHub, Inc. and contributors.

The source URLs above retain the original notices. If these actions are vendored instead of referenced, include their complete licenses and notices with the vendored files.

## Python and research tools

The runtime source imports Python's standard library. Python uses its [own PSF license and incorporated-software notices](https://docs.python.org/3/license.html), not this project's MIT license. No Python interpreter or standard-library source is distributed here.

Local Android tools, analysis libraries, application packages, captures and decompiled application source are outside this release. Mentioning observed service routes does not license the provider's application or grant access to its systems.
