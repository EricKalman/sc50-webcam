import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rtsp_relay import rewrite_client_uri, rewrite_rtsp_response
from token_provider import replace_url_token, with_url_param, _extract_candidate_urls
from sc50_webcam import build_ffmpeg_cmd, RES_PRESETS


class TestRtspRewrite(unittest.TestCase):
    def test_rewrite_client_uri_describe_keeps_query(self):
        up = "rtsp://cloud.example.com:8000/test.sdp?crypt=EXAMPLE_CRYPT"
        self.assertEqual(rewrite_client_uri("DESCRIBE", "rtsp://127.0.0.1:18554/sc50", up), up)
        self.assertEqual(rewrite_client_uri("OPTIONS", "rtsp://127.0.0.1:18554/sc50", up), up)

    def test_rewrite_client_uri_setup_track(self):
        up = "rtsp://cloud.example.com:8000/test.sdp?guid=abc&crypt=deadbeef"
        out = rewrite_client_uri("SETUP", "rtsp://127.0.0.1:18554/sc50/trackID=1", up)
        self.assertEqual(out, "rtsp://cloud.example.com:8000/test.sdp/trackID=1")

    def test_rewrite_rtsp_response_cseq_and_sdp(self):
        hdr = "RTSP/1.0 200 OK\r\nCSeq: 99\r\nContent-Base: rtsp://cloud.example.com/test.sdp/\r\nContent-Length: 44"
        body = b"m=video 0 RTP/AVP 97\r\na=control:trackID=1\r\n"
        out = rewrite_rtsp_response(hdr, body, "rtsp://127.0.0.1:18554/sc50", "7")
        self.assertIn(b"CSeq: 7\r\n", out)
        self.assertIn(b"Content-Base: rtsp://127.0.0.1:18554/sc50/\r\n", out)
        self.assertIn(b"a=control:rtsp://127.0.0.1:18554/sc50/trackID=1", out)
        body_part = out.split(b"\r\n\r\n", 1)[1]
        self.assertIn(f"Content-Length: {len(body_part)}".encode("ascii"), out)


class TestTokenAndQuality(unittest.TestCase):
    def test_replace_url_token(self):
        src = "https://ossx-link.ztehome.com.cn:5443/api?a=1&access_token=EXAMPLE_OLD&b=2"
        dst = replace_url_token(src, "EXAMPLE_NEW")
        self.assertIn("access_token=EXAMPLE_NEW", dst)
        self.assertNotIn("EXAMPLE_OLD", dst)

    def test_with_quality_param_default_zero(self):
        src = "https://ossx-link.ztehome.com.cn:5443/api?quality=3&access_token=EXAMPLE_TOK"
        out = with_url_param(src, "quality", "0")
        self.assertIn("quality=0", out)
        self.assertNotIn("quality=3", out)

    def test_extract_candidate_urls(self):
        log = (
            "msg https://ossx-link.ztehome.com.cn:5443/api/appgw/v1/api/v3/get-stream-token"
            "?oid=EXAMPLE&reqtype=3&access_token=EXAMPLE_TOKEN_A\n"
            "other https://ossx-link.ztehome.com.cn:5443/other?access_token=EXAMPLE_TOKEN_B\n"
        )
        urls = _extract_candidate_urls(log, template="https://example.com/api?access_token=tpl")
        self.assertTrue(urls[0].startswith("https://ossx-link.ztehome.com.cn:5443/api/appgw/v1/api/v3/get-stream-token"))
        self.assertTrue(any("EXAMPLE_TOKEN_B" in u for u in urls))


class TestLowLatencyCommand(unittest.TestCase):
    def test_3k_native_no_scale_and_low_latency_flags(self):
        cmd = build_ffmpeg_cmd("ffmpeg", "rtsp://127.0.0.1:18554/sc50", 2880, 1620)
        self.assertIn("nobuffer", cmd)
        self.assertIn("low_delay", cmd)
        self.assertIn("passthrough", cmd)
        self.assertNotIn("-vf", cmd)       # 3K 原生不缩放
        self.assertNotIn("-r", cmd)        # 不强制 CFR 重排缓冲
        self.assertNotIn("-rw_timeout", cmd)  # 兼容精简版 FFmpeg

    def test_1080p_uses_bilinear_scale(self):
        w, h = RES_PRESETS["1080p"]
        cmd = build_ffmpeg_cmd("ffmpeg", "rtsp://127.0.0.1:18554/sc50", w, h)
        self.assertIn("-vf", cmd)
        self.assertIn("scale=1920:1080:flags=bilinear", cmd)


if __name__ == "__main__":
    unittest.main()
