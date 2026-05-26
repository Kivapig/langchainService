from fastapi import APIRouter
from app.logger import logger

router = APIRouter(prefix="/hello", tags=["Hello World"])


@router.get("", summary="Hello World")
async def hello_world():
    """最简单的问候接口，返回 Hello World 消息。"""
    logger.info("收到 /hello 请求")
    return {"code": 200, "message": "Hello, World!", "data": None}


@router.get("/{name}", summary="个性化问候")
async def hello_name(name: str):
    """传入名字，返回个性化问候语。"""
    logger.info("收到 /hello/%s 请求", name)
    return {"code": 200, "message": f"Hello, {name}!", "data": None}
