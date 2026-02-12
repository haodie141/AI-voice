"""
测试课程 API 返回数据
"""
import requests
import json

# 测试 API
url = "http://localhost:8001/api/oral/courses"

try:
    response = requests.get(url)
    print(f"状态码: {response.status_code}")
    print(f"\n返回数据:")
    
    data = response.json()
    print(json.dumps(data, indent=2, ensure_ascii=False))
    
    # 检查数据结构
    if isinstance(data, list) and len(data) > 0:
        course = data[0]
        print(f"\n课程名称: {course.get('name')}")
        print(f"章节数量: {len(course.get('chapters', []))}")
        
        for chapter in course.get('chapters', []):
            words = chapter.get('words', [])
            print(f"  章节 {chapter.get('chapter_number')}: {chapter.get('name')} - {len(words)} 个单词")
            
            if len(words) > 0:
                print(f"    第一个单词: {words[0]}")
    
except Exception as e:
    print(f"错误: {e}")
