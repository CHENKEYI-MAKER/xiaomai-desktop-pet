FROM --platform=linux/amd64 ubuntu:22.04
ENV DEBIAN_FRONTEND=noninteractive WINEARCH=win64 WINEPREFIX=/root/.wine WINEDEBUG=-all
RUN apt-get update && apt-get install -y --no-install-recommends \
    wine64 wget ca-certificates xvfb cabextract unzip && ln -s /usr/lib/wine/wine64 /usr/local/bin/wine64 && rm -rf /var/lib/apt/lists/*
RUN mkdir -p /root/.wine/drive_c/Python310 && \
    wget -q https://www.python.org/ftp/python/3.10.11/python-3.10.11-embed-amd64.zip -O /tmp/python.zip && \
    unzip -q /tmp/python.zip -d /root/.wine/drive_c/Python310 && \
    sed -i 's/^#import site/import site/' /root/.wine/drive_c/Python310/python310._pth && \
    wget -q https://bootstrap.pypa.io/get-pip.py -O /root/.wine/drive_c/get-pip.py && \
    xvfb-run -a wine64 C:\\Python310\\python.exe C:\\get-pip.py && \
    rm /tmp/python.zip
RUN xvfb-run -a wine64 C:\\Python310\\python.exe -m pip install --no-cache-dir --upgrade pip && \
    xvfb-run -a wine64 C:\\Python310\\python.exe -m pip install --no-cache-dir PySide6==6.8.3 PyInstaller==6.21.0 pynput==1.8.1
WORKDIR /src
COPY main.py ./main.py
COPY assets/base_original_clean_v6.png assets/base_original_clean_v6.png
COPY assets/left_hand_mouse_original_recut_v7.png assets/left_hand_mouse_original_recut_v7.png
COPY assets/right_hand_original_recut_v6.png assets/right_hand_original_recut_v6.png
COPY assets/icon.ico assets/icon.ico
COPY packaging/windows/build-in-container.sh packaging/windows/build-in-container.sh
CMD ["bash", "packaging/windows/build-in-container.sh"]
