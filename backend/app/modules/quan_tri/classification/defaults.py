"""Biên I/O cho cấu hình §17.3. Các hàm trong rules chỉ nhận dữ liệu."""

from importlib.resources import files

import yaml

from app.modules.quan_tri.rules.models import RuleConfig


def load_defaults() -> RuleConfig:
    path = files("app.modules.quan_tri.rules").joinpath("config/v1.yaml")
    return RuleConfig.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
