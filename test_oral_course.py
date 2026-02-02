"""
口语陪练课程管理系统 - 测试脚本
"""
import requests
import json

BASE_URL = "http://115.190.148.121:8080"
TEST_USER_ID = "test_user_001"

def print_section(title):
    print("\n" + "="*60)
    print(f"  {title}")
    print("="*60)

def test_get_learning_content():
    """测试获取学习内容"""
    print_section("1. 获取学习内容")
    
    url = f"{BASE_URL}/api/oral/course/learning-content/{TEST_USER_ID}"
    params = {"course_id": 1}
    
    response = requests.get(url, params=params)
    
    if response.status_code == 200:
        data = response.json()
        print(f"✅ 成功获取学习内容")
        print(f"\n当前章节: {data['chapter']['name']}")
        print(f"章节描述: {data['chapter']['description']}")
        print(f"当前单词索引: {data['current_word_index']}")
        print(f"章节单词数: {len(data['words'])}")
        print(f"\n前3个单词:")
        for word in data['words'][:3]:
            print(f"  - {word['content']} ({word['translation']}) [{word['phonetic']}]")
    else:
        print(f"❌ 请求失败: {response.status_code}")
        print(response.text)

def test_get_progress():
    """测试获取学习进度"""
    print_section("2. 获取学习进度")
    
    url = f"{BASE_URL}/api/oral/course/progress/{TEST_USER_ID}"
    params = {"course_id": 1}
    
    response = requests.get(url, params=params)
    
    if response.status_code == 200:
        data = response.json()
        print(f"✅ 成功获取学习进度")
        print(f"\n用户ID: {data['user_id']}")
        print(f"当前章节ID: {data['current_chapter_id']}")
        print(f"当前单词索引: {data['current_word_index']}")
        print(f"总学习单词数: {data['total_words_learned']}")
        print(f"总练习时长: {data['total_practice_time']} 秒")
        print(f"最后练习时间: {data['last_practice_at']}")
    else:
        print(f"❌ 请求失败: {response.status_code}")
        print(response.text)

def test_get_mistakes():
    """测试获取错误单词"""
    print_section("3. 获取错误单词")
    
    url = f"{BASE_URL}/api/oral/course/mistakes/{TEST_USER_ID}"
    params = {"limit": 10}
    
    response = requests.get(url, params=params)
    
    if response.status_code == 200:
        data = response.json()
        mistakes = data['mistakes']
        print(f"✅ 成功获取错误单词")
        print(f"\n错误单词数: {len(mistakes)}")
        
        if mistakes:
            print("\n错误单词列表:")
            for mistake in mistakes:
                print(f"  - {mistake['content']} ({mistake['translation']})")
                print(f"    错误次数: {mistake['mistake_count']}")
                print(f"    最后错误时间: {mistake['last_mistake_at']}")
        else:
            print("\n暂无错误记录")
    else:
        print(f"❌ 请求失败: {response.status_code}")
        print(response.text)

def test_get_history():
    """测试获取练习历史"""
    print_section("4. 获取练习历史")
    
    url = f"{BASE_URL}/api/oral/course/history/{TEST_USER_ID}"
    params = {"limit": 10}
    
    response = requests.get(url, params=params)
    
    if response.status_code == 200:
        data = response.json()
        history = data['history']
        print(f"✅ 成功获取练习历史")
        print(f"\n历史记录数: {len(history)}")
        
        if history:
            print("\n最近的练习记录:")
            for record in history[:3]:
                print(f"\n  任务ID: {record['task_id']}")
                print(f"  章节: {record['chapter_name']}")
                print(f"  开始时间: {record['start_time']}")
                print(f"  时长: {record['duration']} 秒")
                print(f"  总单词数: {record['total_words']}")
                print(f"  正确数: {record['correct_count']}")
                print(f"  错误数: {record['wrong_count']}")
                print(f"  平均分: {record['average_score']:.1f}")
                if record['summary']:
                    print(f"  摘要: {record['summary'][:50]}...")
        else:
            print("\n暂无练习记录")
    else:
        print(f"❌ 请求失败: {response.status_code}")
        print(response.text)

def test_health():
    """测试服务健康状态"""
    print_section("0. 测试服务健康状态")
    
    url = f"{BASE_URL}/health"
    
    try:
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            print(f"✅ 服务正常运行")
            print(f"响应: {response.json()}")
        else:
            print(f"⚠️ 服务响应异常: {response.status_code}")
    except Exception as e:
        print(f"❌ 无法连接到服务器: {e}")
        return False
    
    return True

def main():
    print("\n" + "🧪 口语陪练课程管理系统 - 测试脚本".center(60, "="))
    print(f"测试服务器: {BASE_URL}")
    print(f"测试用户ID: {TEST_USER_ID}")
    
    # 测试服务健康状态
    if not test_health():
        print("\n❌ 服务器连接失败，请检查服务是否正常运行")
        return
    
    # 运行所有测试
    try:
        test_get_learning_content()
        test_get_progress()
        test_get_mistakes()
        test_get_history()
        
        print("\n" + "="*60)
        print("  ✅ 所有测试完成！")
        print("="*60)
        
    except Exception as e:
        print(f"\n❌ 测试过程中出现错误: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
