"""测试兼容层：校验器已在 Phase 1 下沉到 aiflow.core.schema_lite。

保留本模块，避免改动既有契约测试的 import；新测试可直接用 core。
"""
from aiflow.core.schema_lite import validate

__all__ = ["validate"]