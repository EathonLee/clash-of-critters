"""讀出截圖上的文字（macOS 內建的文字辨識），回傳每行文字和它在畫面上的位置。"""

from dataclasses import dataclass

import Quartz
import Vision
from Foundation import NSData

from .window import Screenshot

LANGUAGES = ["zh-Hant", "en-US"]


@dataclass(frozen=True)
class TextLine:
    """一行文字。x、y 是文字中心在畫面上的比例位置：左上角 (0, 0)，右下角 (1, 1)。"""

    text: str
    x: float
    y: float


def read_text(screenshot: Screenshot) -> list[TextLine]:
    request = Vision.VNRecognizeTextRequest.alloc().init()
    request.setRecognitionLanguages_(LANGUAGES)
    request.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
    request.setUsesLanguageCorrection_(False)   # 遊戲用語不是一般句子，自動校正反而會改錯

    handler = Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(_to_cgimage(screenshot), None)
    handler.performRequests_error_([request], None)

    lines = []
    for observation in request.results() or []:
        box = observation.boundingBox()   # 比例座標，原點在左下角
        lines.append(
            TextLine(
                text=observation.topCandidates_(1)[0].string(),
                x=box.origin.x + box.size.width / 2,
                y=1 - (box.origin.y + box.size.height / 2),
            )
        )
    return lines


def _to_cgimage(screenshot: Screenshot):
    raw = bytes(screenshot.raw)   # BGRA
    provider = Quartz.CGDataProviderCreateWithCFData(NSData.dataWithBytes_length_(raw, len(raw)))
    return Quartz.CGImageCreate(
        screenshot.width,
        screenshot.height,
        8,
        32,
        screenshot.width * 4,
        Quartz.CGColorSpaceCreateDeviceRGB(),
        Quartz.kCGBitmapByteOrder32Little | Quartz.kCGImageAlphaNoneSkipFirst,
        provider,
        None,
        False,
        Quartz.kCGRenderingIntentDefault,
    )
