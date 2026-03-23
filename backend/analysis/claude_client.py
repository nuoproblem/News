"""LLM API 封装（OpenAI 兼容接口）"""

import json
import logging
from typing import Optional

from openai import OpenAI

from backend.config import (
    DAILY_COST_LIMIT,
    LLM_API_KEY,
    LLM_BASE_URL,
    LLM_FALLBACK_MODEL,
    LLM_LONG_TASK_MAX_TOKENS,
    LLM_MAX_RETRIES,
    LLM_MODEL,
    LLM_TIMEOUT_SECONDS,
)
from backend.storage.repositories import ApiUsageRepo

logger = logging.getLogger(__name__)

# 模型价格（每百万 token，人民币折算为美元近似值）
MODEL_PRICING = {
    "MiniMax-M2.5": {"input": 0.29, "output": 1.17},   # ¥2.1 / ¥8.4
    "MiniMax-M2.5-highspeed": {"input": 0.58, "output": 2.33},   # ¥4.2 / ¥16.8
    "qwen3.5-plus": {"input": 0.56, "output": 2.24},
    "qwen-turbo": {"input": 0.04, "output": 0.14},
    "qwen-plus": {"input": 0.11, "output": 0.42},
}

LONG_TASK_PURPOSES = {
    "phase2_deep_analysis",
    "phase3_daily_synthesis",
    "phase3_daily_synthesis_light",
    "phase4_full_translation",
    "phase4_story_deep_dive",
}

FALLBACK_PURPOSES = LONG_TASK_PURPOSES | {
    "phase1_screening",
}

BULK_TASK_PURPOSES = {
    "phase1_screening",
    "phase2_deep_analysis",
}


class ClaudeClient:
    """LLM 客户端（保留类名以减少改动）"""

    def __init__(self, api_usage_repo: Optional[ApiUsageRepo] = None, client=None):
        self.client = client or OpenAI(
            api_key=LLM_API_KEY,
            base_url=LLM_BASE_URL,
            timeout=LLM_TIMEOUT_SECONDS,
            max_retries=0,
        )
        self.default_model = LLM_MODEL
        self.base_url = LLM_BASE_URL
        self.api_usage_repo = api_usage_repo

    def _calculate_cost(self, model: str, input_tokens: int, output_tokens: int) -> float:
        pricing = MODEL_PRICING.get(model, {"input": 0.56, "output": 2.24})
        return (input_tokens * pricing["input"] + output_tokens * pricing["output"]) / 1_000_000

    def _check_budget(self) -> bool:
        if self.api_usage_repo:
            today_cost = self.api_usage_repo.get_today_cost()
            if today_cost >= DAILY_COST_LIMIT:
                logger.warning(f"已达每日预算上限 ${DAILY_COST_LIMIT}，今日已花费 ${today_cost:.4f}")
                return False
        return True

    def call(
        self,
        prompt: str,
        model: str = None,
        max_tokens: int = 4096,
        purpose: str = "",
    ) -> Optional[dict]:
        """调用 LLM API，返回解析后的 JSON 或原始文本"""
        if not self._check_budget():
            return None

        primary_model = model or self._primary_model_for(purpose)
        fallback_model = self._fallback_model_for(primary_model, purpose)
        effective_max_tokens = self._effective_max_tokens(max_tokens=max_tokens, purpose=purpose)

        for attempt in range(LLM_MAX_RETRIES + 1):
            result = self._call_once(
                prompt=prompt,
                model=primary_model,
                max_tokens=effective_max_tokens,
                purpose=purpose,
                attempt=attempt + 1,
                stage="primary",
            )
            if result:
                return result

        if fallback_model:
            return self._call_once(
                prompt=prompt,
                model=fallback_model,
                max_tokens=effective_max_tokens,
                purpose=purpose,
                attempt=1,
                stage="fallback",
            )
        return None

    def _effective_max_tokens(self, max_tokens: int, purpose: str) -> int:
        if purpose in LONG_TASK_PURPOSES:
            return min(max_tokens, LLM_LONG_TASK_MAX_TOKENS)
        return max_tokens

    def _primary_model_for(self, purpose: str) -> str:
        if purpose in BULK_TASK_PURPOSES and LLM_FALLBACK_MODEL:
            return LLM_FALLBACK_MODEL
        return self.default_model

    def _fallback_model_for(self, model: str, purpose: str) -> Optional[str]:
        if purpose not in FALLBACK_PURPOSES:
            return None
        if not LLM_FALLBACK_MODEL or LLM_FALLBACK_MODEL == model:
            return None
        return LLM_FALLBACK_MODEL

    def _call_once(self, prompt: str, model: str, max_tokens: int, purpose: str, attempt: int, stage: str) -> Optional[dict]:
        try:
            response = self.client.chat.completions.create(
                model=model,
                max_tokens=max_tokens,
                messages=[{"role": "user", "content": prompt}],
            )
        except Exception as e:
            logger.warning(
                "LLM API 调用失败: model=%s purpose=%s stage=%s attempt=%s err=%s",
                model,
                purpose,
                stage,
                attempt,
                e,
            )
            return None

        choice = response.choices[0]
        text = choice.message.content or ""

        input_tokens = response.usage.prompt_tokens
        output_tokens = response.usage.completion_tokens
        cost = self._calculate_cost(model, input_tokens, output_tokens)

        if self.api_usage_repo:
            self.api_usage_repo.log(
                model=model,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                cost=cost,
                purpose=purpose,
            )

        logger.info(
            "LLM API 调用完成: model=%s tokens=%s+%s cost=$%.4f purpose=%s stage=%s attempt=%s",
            model,
            input_tokens,
            output_tokens,
            cost,
            purpose,
            stage,
            attempt,
        )

        return {
            "text": text,
            "json": self._extract_json(text),
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cost": cost,
            "model": model,
        }

    def _extract_json(self, text: str):
        """从文本中提取 JSON（支持 markdown 代码块包裹）"""
        # 尝试直接解析
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        # 尝试从 ```json ... ``` 中提取
        if "```json" in text:
            start = text.find("```json") + 7
            end = text.find("```", start)
            if end > start:
                try:
                    return json.loads(text[start:end].strip())
                except json.JSONDecodeError:
                    pass

        # 尝试从 ``` ... ``` 中提取
        if "```" in text:
            start = text.find("```") + 3
            # 跳过可能的语言标识行
            newline = text.find("\n", start)
            if newline > start:
                start = newline + 1
            end = text.find("```", start)
            if end > start:
                try:
                    return json.loads(text[start:end].strip())
                except json.JSONDecodeError:
                    pass

        return None
