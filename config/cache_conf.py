import json
import os
from typing import Any

import redis.asyncio as redis

# 默认值 = 本地开发配置；服务器用 systemd Environment 覆盖。
# 用 127.0.0.1 而不是 localhost: 本机 localhost 会先解析到 IPv6 的 ::1,
# 而 Redis 只监听 IPv4, 每次建连都要先等 ::1 连接被拒(~2s)才回退到 IPv4。
REDIS_HOST = os.getenv("REDIS_HOST", "127.0.0.1")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
REDIS_DB = int(os.getenv("REDIS_DB", "0"))
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD") or None

redis_client = redis.Redis(
    host=REDIS_HOST,
    port=REDIS_PORT,
    db=REDIS_DB,
    password=REDIS_PASSWORD,
    decode_responses=True,  # 将字节数据解码为字符串
    # 本机 Redis 是 5.0.14(Windows 版), 不支持 RESP3 的 HELLO 握手。
    # redis-py 8.x 默认 protocol=3, 所有命令都会报
    # "unknown command `HELLO`" 并被下面的 except 吞掉 -> 缓存静默失效。
    protocol=2,
    # Redis 挂掉时快速失败, 不要让业务请求卡在 TCP 上
    socket_connect_timeout=2,
    socket_timeout=2,
)


async def get_cache(key: str):
    try:
        return await redis_client.get(key)
    except Exception as e:
        print(f"获取缓存失败:{e}")
        return None


async def get_json_cache(key: str):
    """读缓存并反序列化。未命中或出错统一返回 None。"""
    try:
        data = await redis_client.get(key)
        if data is None:
            return None
        return json.loads(data)
    except Exception as e:
        print(f"获取JSON缓存失败:{e}")
        return None


async def set_cache(key: str, value: Any, expire: int = 3600) -> bool:
    """写缓存。非 str/bytes 一律先 json.dumps, 否则 redis-py 会抛 DataError。"""
    try:
        if not isinstance(value, (str, bytes)):
            value = json.dumps(value, ensure_ascii=False)
        await redis_client.set(key, value, ex=expire)
        return True
    except Exception as e:
        print(f"设置缓存失败:{e}")
        return False
