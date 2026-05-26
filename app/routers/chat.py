"""
routers/chat.py
===============
流式问答接口，对接 LangGraph ReAct Agent。
"""

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.logger import logger
from app.agent import aask_stream

router = APIRouter(prefix="/chat", tags=["Chat"])


class ChatRequest(BaseModel):
    message: str


async def _agent_sse_stream(message: str):
    """
    将 aask_stream 产出的 token 包装为 SSE 格式推送给前端。
    SSE 格式：data: <内容>\n\n
    结束信号：data: [DONE]\n\n
    """
    try:
        async for token in aask_stream(message):
            # token 中可能含换行，逐行推送防止 SSE 格式错乱
            for line in token.splitlines(keepends=False):
                yield f"data: {line}\n\n"
            # 如果 token 本身就是换行符，推送换行占位
            if token == "\n":
                yield "data: \n\n"
    except Exception as exc:
        logger.error("Agent 流式推送异常：%s", exc)
        yield f"data: [ERROR] {exc}\n\n"
    finally:
        yield "data: [DONE]\n\n"


@router.post("/stream", summary="流式问答接口（Agent）")
async def chat_stream(req: ChatRequest):
    """
    接收用户消息，经 LangGraph ReAct Agent 处理后
    以 SSE 流式格式逐 token 推送回答。
    """
    logger.info("收到 /chat/stream 请求：%s", req.message)
    return StreamingResponse(
        _agent_sse_stream(req.message),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
