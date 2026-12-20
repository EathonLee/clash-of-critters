"""背景模式：用 scrcpy 從模擬器內部拿畫面、用 ADB 送觸控。

不經過 macOS 的螢幕和滑鼠，所以 BlueStacks 被遮住、切到別的桌面 Space 或有 App 全螢幕時也能跑。
座標一律是遊戲原生像素（BlueStacks 預設 1080x1920），不用量 .env。
"""

import os
import threading
import time
from typing import Any, Callable

import numpy

from .adb import ensure_adb_path
from .window_rect import Point

TAP_HOLD_SECONDS = 0.03      # 觸控按下到放開的間隔
FIRST_FRAME_TIMEOUT = 10.0   # 連線後最多等幾秒收到第一幀
RECONNECT_ATTEMPTS = 3       # 斷線後最多重連幾次
RECONNECT_DELAY = 2.0        # 每次重連之間等幾秒
BLUESTACKS_ADB_ADDRESS = "127.0.0.1:5555"   # BlueStacks 預設的 ADB 位址

FrameListener = Callable[[numpy.ndarray], None]


class Frame:
    """一幀遊戲畫面。對外長得跟 mss 截圖一樣（width、height、BGRA raw），既有的取色和文字辨識都能直接用。"""

    def __init__(self, bgr: numpy.ndarray):
        self.bgr = bgr
        self.height, self.width = bgr.shape[:2]
        self._raw: bytes | None = None

    @property
    def raw(self) -> bytes:
        # 用到才轉，同一幀只轉一次
        if self._raw is None:
            bgra = numpy.empty((self.height, self.width, 4), dtype=numpy.uint8)
            bgra[:, :, :3] = self.bgr
            bgra[:, :, 3] = 255
            self._raw = bgra.tobytes()
        return self._raw


class ScrcpyWindow:
    """跟 screen.window.Window 一樣有 grab / tap / size / screen_position，可以直接交給各玩法的 bot。"""

    def __init__(
        self,
        serial: str | None = None,
        max_fps: int = 60,
        bitrate: int = 16_000_000,
        on_frame: FrameListener | None = None,
    ):
        self._serial = serial
        self._max_fps = max_fps
        self._bitrate = bitrate
        self._on_frame = on_frame
        self._client: Any = None
        self._scrcpy: Any = None
        self._lock = threading.Lock()
        self._latest_frame: numpy.ndarray | None = None
        self._latest_frame_time = 0.0
        self._first_frame = threading.Event()

    # ---------- 連線 ----------
    def start(self) -> None:
        self._connect()

    def stop(self) -> None:
        if self._client is not None:
            self._client.stop()
            self._client = None

    def _connect(self) -> None:
        import scrcpy
        from adbutils import adb

        ensure_adb_path()
        self._scrcpy = scrcpy

        devices = adb.device_list()
        if not devices:
            # BlueStacks 重開後 adb server 不會自己連回去，要手動 connect 一次
            try:
                adb.connect(self._serial or BLUESTACKS_ADB_ADDRESS, timeout=3.0)
            except Exception as error:   # 沒在聽、逾時等等，下面統一報錯
                print("adb connect 失敗：", error)
            devices = adb.device_list()
        if not devices:
            raise RuntimeError("找不到任何 ADB 裝置，請確認 BlueStacks 已啟動，並在設定裡開啟 ADB。")
        device = adb.device(serial=self._serial) if self._serial else devices[0]
        device.shell("pkill -f com.genymobile.scrcpy.Server || true")   # 清掉上次沒關乾淨的 server

        client = _make_client(scrcpy, device, self._bitrate, self._max_fps)
        self._first_frame.clear()
        client.add_listener(scrcpy.EVENT_INIT, lambda: print("scrcpy 連線成功：" + device.serial))
        client.add_listener(scrcpy.EVENT_FRAME, self._receive_frame)
        client.start(threaded=True)

        if not self._first_frame.wait(timeout=FIRST_FRAME_TIMEOUT):
            client.stop()
            raise RuntimeError("等不到 scrcpy 的第一幀畫面")
        self._client = client

    def _reconnect(self) -> None:
        self.stop()
        for attempt in range(1, RECONNECT_ATTEMPTS + 1):
            print(f"scrcpy 斷線，第 {attempt} 次重連")
            try:
                self._connect()
                return
            except Exception as error:   # adb / socket 失敗的種類很多，統一重試
                print("  重連失敗：", error)
                time.sleep(RECONNECT_DELAY)
        raise RuntimeError(f"scrcpy 重連 {RECONNECT_ATTEMPTS} 次都失敗，停止")

    def _receive_frame(self, frame: numpy.ndarray | None) -> None:
        if frame is None:
            return
        with self._lock:
            self._latest_frame = frame
            self._latest_frame_time = time.time()
        self._first_frame.set()
        if self._on_frame is not None:
            try:
                self._on_frame(frame)
            except Exception as error:   # 外部的統計回呼出錯，不能把串流執行緒弄死
                print("on_frame 回呼出錯：", error)

    # ---------- 截圖與點擊 ----------
    @property
    def alive(self) -> bool:
        return self._client is not None and self._client.alive

    def grab(self) -> Frame:
        """最新的一幀。畫面沒變時 scrcpy 不會送新幀，所以拿到的可能是幾秒前的，但內容仍是現在的畫面。"""
        if not self.alive:
            self._reconnect()
        with self._lock:
            frame = self._latest_frame
        if frame is None:
            raise RuntimeError("scrcpy 還沒收到任何畫面")
        return Frame(frame)

    @property
    def last_frame_age(self) -> float:
        """距離上次收到新幀過了幾秒。"""
        with self._lock:
            return time.time() - self._latest_frame_time

    @property
    def size(self) -> tuple[int, int]:
        with self._lock:
            frame = self._latest_frame
        if frame is None:
            raise RuntimeError("scrcpy 還沒收到任何畫面")
        return frame.shape[1], frame.shape[0]

    def tap(self, point: Point) -> None:
        control = self._client.control
        control.touch(point.x, point.y, self._scrcpy.ACTION_DOWN)
        time.sleep(TAP_HOLD_SECONDS)
        control.touch(point.x, point.y, self._scrcpy.ACTION_UP)

    def screen_position(self, point: Point) -> tuple[int, int]:
        """給人看的座標：背景模式就是遊戲原生像素。"""
        return point.x, point.y


def _make_client(scrcpy: Any, device: Any, bitrate: int, max_fps: int) -> Any:
    """BlueStacks Air 用預設 encoder 會失敗，要指定 c2.android.avc.encoder；也關掉聲音和 frame meta。"""

    class BlueStacksClient(scrcpy.Client):
        def _deploy_server(self) -> None:
            server_root = os.path.abspath(os.path.dirname(scrcpy.__file__))
            server_file_path = os.path.join(server_root, "scrcpy-server.jar")
            if self._remote_jar_size() != os.path.getsize(server_file_path):
                self.device.sync.push(server_file_path, self._SERVER_REMOTE_PATH)
            self._server_stream = self.device.shell(
                [
                    "CLASSPATH=/data/local/tmp/scrcpy-server.jar",
                    "app_process",
                    "/",
                    "com.genymobile.scrcpy.Server",
                    scrcpy.core.SCRCPY_SERVER_VERSION,
                    "video=true",
                    "audio=false",
                    "control=true",
                    "tunnel_forward=true",
                    "cleanup=true",
                    f"max_size={self.max_width}",
                    "video_codec=h264",
                    "video_encoder=c2.android.avc.encoder",
                    f"max_fps={self.max_fps}",
                    "send_dummy_byte=true",
                    "send_device_meta=true",
                    "send_codec_meta=true",
                    "send_frame_meta=false",
                ],
                stream=True,
            )
            self._server_stream.read(10)

        def _iter_frames(self):
            # 關掉 frame meta 後，串流是純 H.264，要自己 parse
            from av.codec import CodecContext

            codec = CodecContext.create("h264", "r")
            try:
                while self.alive:
                    try:
                        raw = self._video_socket.recv(0x10000)
                        if not raw:
                            self.alive = False
                            return
                        for packet in codec.parse(raw):
                            for decoded in codec.decode(packet):
                                array = decoded.to_ndarray(format="bgr24")
                                self.last_frame = array
                                self.resolution = (array.shape[1], array.shape[0])
                                yield array
                    except BlockingIOError:
                        time.sleep(0.01)
                        if not self.block_frame:
                            yield None
            except Exception:
                if not self.alive:
                    return            # 是 stop() 關掉 socket 造成的，正常結束
                # 串流執行緒出錯就會結束；標成斷線，grab() 才會去重連，而不是一直拿到最後那張舊畫面
                self.alive = False
                raise

    return BlueStacksClient(
        device=device,
        max_width=0,              # 0 = 原生解析度
        bitrate=bitrate,
        max_fps=max_fps,
        stay_awake=False,
        connection_timeout=5000,
    )
