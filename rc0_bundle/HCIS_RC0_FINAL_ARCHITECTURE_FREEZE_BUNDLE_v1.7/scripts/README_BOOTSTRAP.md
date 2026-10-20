# Third-Party Bootstrap

## Windows
Run:
`powershell -ExecutionPolicy Bypass -File .\scripts\bootstrap_third_party.ps1`

## Linux/macOS
Run:
`bash ./scripts/bootstrap_third_party.sh`

## Important
The bootstrap clones source code only.
The IMPLEMENTER must create isolated runtime environments and install dependencies according to each upstream project.

Recommended:
- HCIS core: Python 3.12
- DeezyMatch legacy NLP env: Python 3.9 if required
- T-Res: dedicated env
- MinerU: dedicated env/tool service
- PaddleOCR: dedicated env if core dependency conflicts
- MapReader: dedicated env

Core pip pins:
- `DeezyMatch==1.3.4`
- `networkx==3.6.1`

Never silently upgrade a pinned component.
