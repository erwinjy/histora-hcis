HCIS 桌面版（打包产物说明）
==========================

跑起来
------
1. 双击 `dist/HCIS/HCIS.exe`。
2. 首次启动会在 exe 同级目录建 `runtime/config` 与 `runtime/workspace`，
   然后打印形如 `服务地址 http://127.0.0.1:8765` 的一行，浏览器自动打开。
3. 关掉那个黑色窗口 = 停止服务。数据全在 `runtime/workspace` 里，不会碰
   `%APPDATA%\HCIS` 里开发机已有的工作区指针（启动器用 setdefault 把
   `HCIS_APP_CONFIG_DIR` / `HCIS_WORKSPACE_ROOT` 钉在本目录）。
4. 端口被占用时自动换空闲端口，以窗口里打印的实际地址为准。
5. 要一个独立实例：把 `dist/HCIS` 整个目录复制到别处再双击即可。
   要指到别的工作区：先设 `HCIS_WORKSPACE_ROOT=<路径>` 和
   `HCIS_APP_CONFIG_DIR=<路径>` 再启动。

重新打包
--------
    cd desktop
    ..\histora-instrument>  npm run build          # 产出 dist/ 作为随包前端
    python -m PyInstaller --noconfirm HCIS.spec    # 产出 dist/HCIS/HCIS.exe

已知取舍（不是遗漏）
--------------------
- 不打进包：paddle / paddleocr / cv2（约 500MB，且带 GPU DLL）。
  后果：这个 exe 里"扫描→OCR"链会用不了，界面会显示 UNAVAILABLE /
  RESOURCES_MISSING 之类真实状态，而不是假装跑通。需要 OCR 请用源码环境。
- 不打进包：tkinter / matplotlib / PyQt5 / IPython / torch / transformers /
  scipy / sklearn，本程序不使用。
- 语料库（`hcis/corpus`，1GB+）不在包内：exe 起来是一个全新空工作区，
  所有屏先显示空态；要载真史料走采集/导入流程。
- 控制台窗口保留着：端口、健康检查结果、失败原因都在里面，出事时能查。
