"""Decoder tests for Extension A2 order recovery (synthetic calldata; no network)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ext_a2_collect import decode_orders  # noqa: E402

V1 = "0x4bfb41d5b3570defd03c39a9a4d8de6bd8b8982e"
V2 = "0xe111180000d2663c0091e4f400237545b87b996b"
A_MAKER, A_SIGNER = "0x" + "11" * 20, "0x" + "22" * 20


def w(x):
    return format(x, "064x") if isinstance(x, int) else x[2:].rjust(64, "0")


def calldata(words):
    return "0xdeadbeef" + "".join(w(x) for x in words)


def v2_order(maker, signer, side, st):
    return [12345, maker, signer, 7, 100, 200, side, st, 1_700_000_000_000, 0, 0, 0x180]


def v1_order(maker, signer, side, st):
    return [12345, maker, signer, 0, 7, 100, 200, 0, 0, 0, side, st, 0x1a0]


def test_v2_proxy_order_decoded():
    o = decode_orders(calldata([0x20] + v2_order(A_MAKER, A_SIGNER, 0, 1)), V2)
    assert o == [{"maker": A_MAKER, "signer": A_SIGNER, "sigtype": 1, "side": 0, "version": "v2"}]


def test_v1_safe_order_decoded():
    o = decode_orders(calldata([0x20] + v1_order(A_MAKER, A_SIGNER, 1, 2)), V1)
    assert len(o) == 1 and o[0]["sigtype"] == 2 and o[0]["signer"] == A_SIGNER


def test_eoa_and_1271_require_signer_equals_maker():
    assert decode_orders(calldata([0x20] + v2_order(A_MAKER, A_SIGNER, 0, 0)), V2) == []
    assert decode_orders(calldata([0x20] + v2_order(A_MAKER, A_SIGNER, 0, 3)), V2) == []
    assert len(decode_orders(calldata([0x20] + v2_order(A_MAKER, A_MAKER, 0, 3)), V2)) == 1


def test_invalid_enum_values_rejected():
    assert decode_orders(calldata([0x20] + v2_order(A_MAKER, A_SIGNER, 2, 1)), V2) == []
    assert decode_orders(calldata([0x20] + v2_order(A_MAKER, A_SIGNER, 0, 4)), V2) == []


def test_unknown_contract_not_decoded():
    assert decode_orders(calldata([0x20] + v2_order(A_MAKER, A_SIGNER, 0, 1)), "0x" + "99" * 20) == []
