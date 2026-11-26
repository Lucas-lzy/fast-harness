"""敏感信息加解密：基于 Windows DPAPI。

用于加密模型组的 api_key 等敏感字段后存入 SQLite，使用前解密。
DPAPI 将密钥绑定到当前 Windows 用户账户，无需自行管理密钥。
"""

from __future__ import annotations

import base64

import win32crypt


def encrypt(plaintext: str) -> str:
    """加密明文字符串，返回 base64 编码的密文（用于存库）。

    参数:
        plaintext: 待加密的明文（如 api_key）。

    返回:
        base64 字符串形式的密文。
    """
    # CryptProtectData 加密字节流，绑定当前用户账户
    blob: bytes = win32crypt.CryptProtectData(
        plaintext.encode("utf-8"),
        None,  # 数据描述，可不传
        None,  # 附加熵，不传（绑定用户即可）
        None,
        None,
        0,
    )
    return base64.b64encode(blob).decode("ascii")


def decrypt(ciphertext_b64: str) -> str:
    """解密 base64 密文，返回明文字符串。

    参数:
        ciphertext_b64: base64 编码的密文。

    返回:
        解密后的明文。

    异常:
        win32crypt.error: 若当前用户与加密用户不一致（解密失败）。
    """
    blob = base64.b64decode(ciphertext_b64.encode("ascii"))
    _, decoded = win32crypt.CryptUnprotectData(blob, None, None, None, 0)
    return decoded.decode("utf-8")
