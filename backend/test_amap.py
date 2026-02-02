import asyncio
from app.services.amap_service import get_amap_service

async def test():
    try:
        service = get_amap_service()
        print(f"API Key: {service.api_key}")
        result = await service.geocode("北京市朝阳区")
        print(f"Result: {result}")
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test())
