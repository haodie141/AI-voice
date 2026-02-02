"""
高德地图服务模块
封装高德地图 API 调用
"""
import httpx
from typing import Dict, List, Optional, Any
from app.config import settings


class AmapService:
    """高德地图服务类"""

    BASE_URL = "https://restapi.amap.com/v3"

    def __init__(self, api_key: str = None):
        self.api_key = api_key or getattr(settings, "AMAP_API_KEY", None)
        if not self.api_key:
            raise ValueError("高德地图 API Key 未配置")

    async def _request(self, endpoint: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """发送 HTTP 请求"""
        params["key"] = self.api_key

        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(f"{self.BASE_URL}/{endpoint}", params=params)
            
            # 记录请求信息，便于调试
            # print(f"🌐 [Amap Request] {endpoint}: {params}")
            
            response.raise_for_status()
            data = response.json()

            if data.get("status") != "1":
                error_msg = data.get("info", "未知错误")
                infocode = data.get("infocode")
                print(f"❌ [高德地图 API 错误] {infocode}: {error_msg}")
                raise Exception(f"高德地图 API 错误: {error_msg} (代码: {infocode})")

            return data

    def _is_coordinate(self, text: Any) -> bool:
        """检查字符串是否为经纬度坐标（格式：经度,纬度）"""
        if not isinstance(text, str) or "," not in text:
            return False
        try:
            parts = text.split(",")
            if len(parts) != 2:
                return False
            float(parts[0])
            float(parts[1])
            return True
        except (ValueError, TypeError):
            return False

    async def _resolve_to_coordinate(self, text: str, city: Optional[str] = None) -> str:
        """确保返回的是经纬度坐标，如果是地址则先进行地理编码"""
        if self._is_coordinate(text):
            return text
        
        # 尝试地理编码
        try:
            print(f"🔍 [自动地理编码] 地址: {text}")
            geo_data = await self.geocode(text, city)
            location = geo_data.get("location")
            if not location:
                raise Exception(f"无法获取地址 '{text}' 的坐标")
            print(f"✅ [自动地理编码成功] {text} -> {location}")
            return location
        except Exception as e:
            print(f"⚠️ [自动地理编码失败] {text}: {str(e)}")
            raise Exception(f"无法找到地址 '{text}' 的精确坐标，请提供更具体的地址。")

    async def geocode(self, address: str, city: Optional[str] = None) -> Dict[str, Any]:
        """
        地理编码：将地址转换为经纬度坐标

        Args:
            address: 要转换的地址
            city: 指定城市，提高准确性（可选）

        Returns:
            包含经纬度坐标的字典
        """
        params = {"address": address}
        if city:
            params["city"] = city

        data = await self._request("geocode/geo", params)

        if not data.get("geocodes"):
            raise Exception(f"未找到地址: {address}")

        geocode = data["geocodes"][0]
        return {
            "formatted_address": geocode.get("formatted_address"),
            "location": geocode.get("location"),  # 经度,纬度
            "level": geocode.get("level"),
            "adcode": geocode.get("adcode"),
            "province": geocode.get("province"),
            "city": geocode.get("city"),
            "district": geocode.get("district")
        }

    async def reverse_geocode(self, location: str, radius: int = 1000) -> Dict[str, Any]:
        """
        逆地理编码：将经纬度坐标转换为地址信息

        Args:
            location: 经纬度坐标，格式：经度,纬度
            radius: 搜索半径，默认 1000 米

        Returns:
            包含地址信息的字典
        """
        params = {"location": location, "radius": radius}

        data = await self._request("geocode/regeo", params)

        if not data.get("regeocode"):
            raise Exception(f"未找到坐标: {location}")

        regeocode = data["regeocode"]
        return {
            "formatted_address": regeocode.get("formatted_address"),
            "addressComponent": regeocode.get("addressComponent", {}),
            "pois": regeocode.get("pois", [])
        }

    async def search_poi(
        self,
        keywords: str,
        city: Optional[str] = None,
        types: Optional[str] = None,
        page_size: int = 20,
        page_num: int = 1
    ) -> Dict[str, Any]:
        """
        关键字搜索 POI

        Args:
            keywords: 搜索关键字
            city: 指定城市（可选）
            types: POI 类型代码（可选）
            page_size: 每页结果数，默认 20
            page_num: 页码，默认 1

        Returns:
            包含 POI 列表的字典
        """
        params = {
            "keywords": keywords,
            "offset": page_size,
            "page": page_num,
            "extensions": "all"
        }

        if city:
            params["city"] = city
        if types:
            params["types"] = types

        data = await self._request("place/text", params)

        return {
            "count": data.get("count", 0),
            "pois": data.get("pois", []),
            "suggestion": data.get("suggestion", [])
        }

    async def search_around(
        self,
        location: str,
        keywords: Optional[str] = None,
        types: Optional[str] = None,
        radius: int = 3000,
        page_size: int = 20,
        page_num: int = 1
    ) -> Dict[str, Any]:
        """
        周边搜索

        Args:
            location: 中心点坐标，格式：经度,纬度，或中心点地址
            keywords: 搜索关键字（可选）
            types: POI 类型代码（可选）
            radius: 搜索半径，默认 3000 米
            page_size: 每页结果数，默认 20
            page_num: 页码，默认 1

        Returns:
            包含 POI 列表的字典
        """
        # 自动转换地址为坐标
        coord = await self._resolve_to_coordinate(location)

        params = {
            "location": coord,
            "radius": radius,
            "offset": page_size,
            "page": page_num,
            "extensions": "all"
        }

        if keywords:
            params["keywords"] = keywords
        if types:
            params["types"] = types

        data = await self._request("place/around", params)

        return {
            "count": data.get("count", 0),
            "pois": data.get("pois", []),
            "suggestion": data.get("suggestion", [])
        }

    async def driving_route(
        self,
        origin: str,
        destination: str,
        waypoints: Optional[str] = None,
        strategy: int = 0
    ) -> Dict[str, Any]:
        """
        驾车路径规划

        Args:
            origin: 起点地址或经纬度
            destination: 终点地址或经纬度
            waypoints: 途经点，多个点用 ; 分隔（可选）
            strategy: 路径策略，默认 0（速度优先）
                0: 速度优先
                1: 费用优先
                2: 距离优先
                3: 不走高速

        Returns:
            包含路径规划的字典
        """
        # 自动将地址解析为坐标
        origin_coord = await self._resolve_to_coordinate(origin)
        dest_coord = await self._resolve_to_coordinate(destination)

        params = {
            "origin": origin_coord,
            "destination": dest_coord,
            "strategy": strategy,
            "extensions": "all"
        }

        if waypoints:
            params["waypoints"] = waypoints

        data = await self._request("direction/driving", params)

        if not data.get("route"):
            raise Exception("未找到驾车路线")

        route = data["route"]
        paths = route.get("paths", [])

        if not paths:
            raise Exception("未找到驾车路线")

        path = paths[0]
        return {
            "distance": path.get("distance"),  # 总距离（米）
            "duration": path.get("duration"),  # 总时间（秒）
            "steps": path.get("steps", []),  # 详细步骤
            "restriction": path.get("restriction"),  # 限行信息
            "tolls": path.get("tolls"),  # 途经收费站
            "toll_distance": path.get("toll_distance")  # 收费路段距离
        }

    async def walking_route(self, origin: str, destination: str) -> Dict[str, Any]:
        """
        步行路径规划

        Args:
            origin: 起点地址或经纬度
            destination: 终点地址或经纬度

        Returns:
            包含路径规划的字典
        """
        # 自动将地址解析为坐标
        origin_coord = await self._resolve_to_coordinate(origin)
        dest_coord = await self._resolve_to_coordinate(destination)

        params = {
            "origin": origin_coord,
            "destination": dest_coord,
            "extensions": "all"
        }

        data = await self._request("direction/walking", params)

        if not data.get("route"):
            raise Exception("未找到步行路线")

        route = data["route"]
        paths = route.get("paths", [])

        if not paths:
            raise Exception("未找到步行路线")

        path = paths[0]
        return {
            "distance": path.get("distance"),  # 总距离（米）
            "duration": path.get("duration"),  # 总时间（秒）
            "steps": path.get("steps", [])  # 详细步骤
        }

    async def transit_route(
        self,
        origin: str,
        destination: str,
        city: str,
        strategy: int = 0
    ) -> Dict[str, Any]:
        """
        公交路径规划

        Args:
            origin: 起点地址或经纬度
            destination: 终点地址或经纬度
            city: 城市名称
            strategy: 公交策略，默认 0（最快捷）
                0: 最快捷
                1: 最经济
                2: 最少换乘
                3: 最少步行
                5: 不乘地铁

        Returns:
            包含路径规划的字典
        """
        # 自动将地址解析为坐标
        origin_coord = await self._resolve_to_coordinate(origin, city)
        dest_coord = await self._resolve_to_coordinate(destination, city)

        params = {
            "origin": origin_coord,
            "destination": dest_coord,
            "city": city,
            "strategy": strategy,
            "extensions": "all"
        }

        data = await self._request("direction/transit/integrated", params)

        if not data.get("route"):
            raise Exception("未找到公交路线")

        route = data["route"]
        transits = route.get("transits", [])

        if not transits:
            raise Exception("未找到公交路线")

        return {
            "transits": transits,  # 公交方案列表
            "total": len(transits)
        }

    async def input_tips(
        self,
        keywords: str,
        city: Optional[str] = None,
        datatype: str = "all"
    ) -> Dict[str, Any]:
        """
        输入提示

        Args:
            keywords: 输入关键字
            city: 指定城市（可选）
            datatype: 返回数据类型，默认 all
                all: 返回全部
                poi: 返回 POI
                bus: 返回公交站点

        Returns:
            包含提示建议的字典
        """
        params = {
            "keywords": keywords,
            "datatype": datatype
        }

        if city:
            params["city"] = city

        data = await self._request("assistant/inputtips", params)

        return {
            "tips": data.get("tips", [])
        }

    async def distance_calculate(
        self,
        origins: str,
        destination: str,
        type: int = 1
    ) -> Dict[str, Any]:
        """
        距离计算

        Args:
            origins: 起点坐标，多个点用 ; 分隔
            destination: 终点坐标
            type: 距离类型
                1: 直线距离
                3: 驾车距离

        Returns:
            包含距离信息的字典
        """
        params = {
            "origins": origins,
            "destination": destination,
            "type": type
        }

        data = await self._request("distance", params)

        return {
            "results": data.get("results", [])
        }


# 全局实例
_amap_service: Optional[AmapService] = None


def get_amap_service() -> AmapService:
    """获取高德地图服务实例"""
    global _amap_service
    if _amap_service is None:
        _amap_service = AmapService()
    return _amap_service
