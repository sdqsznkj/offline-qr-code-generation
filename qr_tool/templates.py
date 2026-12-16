"""模板持久化 —— 把一组二维码样式配置保存为可复用的模板。

存储位置：用户主目录下的 .qr_tool/templates.json（不污染项目目录，离线可用）。
模板只保存样式配置，不保存二维码内容。
"""

from __future__ import annotations

import json
import os
from typing import Dict, List

from .core import QRConfig

TEMPLATE_DIR = os.path.join(os.path.expanduser("~"), ".qr_tool")
TEMPLATE_FILE = os.path.join(TEMPLATE_DIR, "templates.json")

# 模板里不保存内容：每条二维码的内容由用户在批量时决定
_EXCLUDE_KEYS = {"content", "caption"}


def _ensure_dir():
    os.makedirs(TEMPLATE_DIR, exist_ok=True)


def load_templates() -> Dict[str, dict]:
    """读取所有模板，返回 {名称: 配置 dict}。文件不存在时返回空。"""
    if not os.path.exists(TEMPLATE_FILE):
        return {}
    try:
        with open(TEMPLATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_templates(templates: Dict[str, dict]) -> None:
    _ensure_dir()
    with open(TEMPLATE_FILE, "w", encoding="utf-8") as f:
        json.dump(templates, f, ensure_ascii=False, indent=2)


def template_names() -> List[str]:
    return sorted(load_templates().keys())


def save_template(name: str, config: QRConfig) -> None:
    """保存配置（去掉 content/caption）为模板。"""
    name = name.strip()
    if not name:
        raise ValueError("模板名称不能为空")
    data = config.to_dict()
    for key in _EXCLUDE_KEYS:
        data.pop(key, None)
    templates = load_templates()
    templates[name] = data
    save_templates(templates)


def load_template(name: str) -> QRConfig:
    """按模板名构造 QRConfig。模板不存在时抛 KeyError。"""
    templates = load_templates()
    if name not in templates:
        raise KeyError(f"模板不存在：{name}")
    return QRConfig.from_dict(templates[name])


def delete_template(name: str) -> None:
    templates = load_templates()
    templates.pop(name, None)
    save_templates(templates)


def rename_template(old: str, new: str) -> None:
    new = new.strip()
    if not new:
        raise ValueError("模板名称不能为空")
    templates = load_templates()
    if old not in templates:
        raise KeyError(f"模板不存在：{old}")
    templates[new] = templates.pop(old)
    save_templates(templates)
