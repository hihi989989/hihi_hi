"""数据格式：模型的两次输出都用 pydantic 约束和校验。"""
import re
from typing import List, Literal

from pydantic import BaseModel, Field, field_validator


class TestPoint(BaseModel):
    __test__ = False
    # 不用 Field(pattern=...)：Ollama 0.5.7 把 schema 转成语法时解析不了 \d，会返回 500
    id: str = Field(description="编号，格式 R-01")
    requirement_ref: str = Field(min_length=4, description="从需求文档原样复制的一句话")
    test_point: str = Field(min_length=4, description="要验证什么，具体、可判断对错")
    method: Literal["自动", "人工", "不适用"] = Field(
        description="能写成自动化测试的填“自动”；要人看的填“人工”；需求明确不做的填“不适用”"
    )
    priority: Literal["P0", "P1", "P2"]

    @field_validator("id")
    @classmethod
    def id_format(cls, v):
        if not re.fullmatch(r"R-\d{2}", v):
            raise ValueError(f"编号格式应为 R-01，实际是 {v!r}")
        return v


class TestPlan(BaseModel):
    __test__ = False  # 名字以 Test 开头，告诉 pytest 这不是测试类
    points: List[TestPoint] = Field(min_length=1)

    @field_validator("points")
    @classmethod
    def ids_unique(cls, v):
        ids = [p.id for p in v]
        if len(ids) != len(set(ids)):
            raise ValueError(f"编号重复：{ids}")
        return v


class Coverage(BaseModel):
    covered_by: List[str] = Field(description="能验证这个测试点的现有测试函数名；没有就 []")
    note: str = Field(description="一句话说明为什么算覆盖或没覆盖")
