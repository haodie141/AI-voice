import hmac
import hashlib
import time
import base64
import struct
import random
from typing import Dict

class AccessToken:
    VERSION = "001"
    
    # Privileges
    PrivPublishStream = 0
    privPublishAudioStream = 1
    privPublishVideoStream = 2
    privPublishDataStream = 3
    PrivSubscribeStream = 4

    def __init__(self, app_id: str, app_key: str, room_id: str, user_id: str):
        self.app_id = app_id
        self.app_key = app_key
        self.room_id = room_id
        self.user_id = user_id
        self.issued_at = int(time.time())
        self.expire_at = 0
        self.nonce = random.randint(0, 2**31 - 1)
        self.privileges = {}

    def add_privilege(self, privilege: int, expire_timestamp: int):
        self.privileges[privilege] = expire_timestamp
        if privilege == self.PrivPublishStream:
            self.privileges[self.privPublishAudioStream] = expire_timestamp
            self.privileges[self.privPublishVideoStream] = expire_timestamp
            self.privileges[self.privPublishDataStream] = expire_timestamp

    def set_expire_time(self, expire_timestamp: int):
        self.expire_at = expire_timestamp

    def _pack_string(self, s: str) -> bytes:
        data = s.encode('utf-8')
        return struct.pack('<H', len(data)) + data

    def _pack_int_map(self, m: Dict[int, int]) -> bytes:
        res = struct.pack('<H', len(m))
        for k in sorted(m.keys()):
            res += struct.pack('<H', k)
            res += struct.pack('<I', m[k])
        return res

    def pack_msg(self) -> bytes:
        res = struct.pack('<I', self.nonce)
        res += struct.pack('<I', self.issued_at)
        res += struct.pack('<I', self.expire_at)
        res += self._pack_string(self.room_id)
        res += self._pack_string(self.user_id)
        res += self._pack_int_map(self.privileges)
        return res

    def serialize(self) -> str:
        msg = self.pack_msg()
        signature = hmac.new(self.app_key.encode('utf-8'), msg, hashlib.sha256).digest()
        
        # Binary content: [len_msg(short) + msg] + [len_sig(short) + sig]
        # ByteBuf.java's put(byte[]) adds short length prefix
        content = struct.pack('<H', len(msg)) + msg
        content += struct.pack('<H', len(signature)) + signature
        
        return self.VERSION + self.app_id + base64.b64encode(content).decode('utf-8')
