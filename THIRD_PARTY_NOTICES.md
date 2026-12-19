# Third-Party Notices

PaperBridge (论文译读) is a minimalist desktop/web wrapper focused on DeepSeek-powered academic PDF translation and side-by-side bilingual reading. It relies on the following open-source projects:

## 1. PDFMathTranslate-next (`pdf2zh-next` 2.10.2)
- **Repository:** https://github.com/PDFMathTranslate-next/PDFMathTranslate-next
- **License:** GNU Affero General Public License v3.0 (**AGPL-3.0**)
- **Role:** Core CLI translation pipeline, formula/layout orchestration, and DeepSeek API integration.

## 2. BabelDOC (`babeldoc` 0.7.1)
- **Repository:** https://github.com/funstory-ai/BabelDOC
- **License:** GNU Affero General Public License v3.0 (**AGPL-3.0**)
- **Role:** Document layout analysis, font/CMap handling, equation preservation, and PDF reconstruction.

---

> Because PaperBridge wraps and depends on **AGPL-3.0** licensed components, this repository is distributed under **AGPL-3.0** (see [`LICENSE`](./LICENSE)) rather than MIT or Apache licenses. Anyone modifying or hosting this software as a network service must comply with the terms of the GNU Affero General Public License v3.0.
