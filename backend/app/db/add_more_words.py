"""
批量添加单词到现有课程
为儿童英语入门课程添加更多单词，总数约100个
"""
from sqlalchemy.orm import Session
from app.model.oral_course import Course, Chapter, Word
from app.database import SessionLocal


def add_more_words(db: Session):
    """为现有章节添加更多单词"""
    
    # 获取现有课程
    course = db.query(Course).filter(Course.name == "儿童英语入门").first()
    if not course:
        print("❌ 课程不存在，请先初始化课程")
        return
    
    print(f"📚 课程: {course.name}")
    print(f"   当前章节数: {len(course.chapters)}")
    
    # 获取章节
    chapter1 = db.query(Chapter).filter(Chapter.course_id == course.id, Chapter.chapter_number == 1).first()
    chapter2 = db.query(Chapter).filter(Chapter.course_id == course.id, Chapter.chapter_number == 2).first()
    chapter3 = db.query(Chapter).filter(Chapter.course_id == course.id, Chapter.chapter_number == 3).first()
    
    if not all([chapter1, chapter2, chapter3]):
        print("❌ 缺少章节，请先初始化课程")
        return
    
    # 获取当前各章节的单词数量
    current_count_ch1 = db.query(Word).filter(Word.chapter_id == chapter1.id).count()
    current_count_ch2 = db.query(Word).filter(Word.chapter_id == chapter2.id).count()
    current_count_ch3 = db.query(Word).filter(Word.chapter_id == chapter3.id).count()
    
    print(f"   当前单词数: 第1章({current_count_ch1}) + 第2章({current_count_ch2}) + 第3章({current_count_ch3})")
    
    added_count = 0
    
    # ============ 第一章：问候语 - 添加更多日常用语 ============
    new_words_chapter1 = [
        {"word_number": current_count_ch1 + 1, "content": "Please", "phonetic": "pliːz", "translation": "请", "example_sentence": "Please sit down.", "difficulty": 1},
        {"word_number": current_count_ch1 + 2, "content": "Sorry", "phonetic": "ˈsɒri", "translation": "对不起", "example_sentence": "I'm sorry.", "difficulty": 1},
        {"word_number": current_count_ch1 + 3, "content": "Excuse me", "phonetic": "ɪkˈskjuːs miː", "translation": "打扰一下", "example_sentence": "Excuse me, where is the bathroom?", "difficulty": 2},
        {"word_number": current_count_ch1 + 4, "content": "How are you", "phonetic": "haʊ ɑːr juː", "translation": "你好吗", "example_sentence": "How are you today?", "difficulty": 1},
        {"word_number": current_count_ch1 + 5, "content": "I'm fine", "phonetic": "aɪm faɪn", "translation": "我很好", "example_sentence": "I'm fine, thank you.", "difficulty": 1},
        {"word_number": current_count_ch1 + 6, "content": "Nice to meet you", "phonetic": "naɪs tuː miːt juː", "translation": "很高兴认识你", "example_sentence": "Nice to meet you!", "difficulty": 2},
        {"word_number": current_count_ch1 + 7, "content": "What's your name", "phonetic": "wɒts jɔːr neɪm", "translation": "你叫什么名字", "example_sentence": "What's your name?", "difficulty": 2},
        {"word_number": current_count_ch1 + 8, "content": "My name is", "phonetic": "maɪ neɪm ɪz", "translation": "我的名字是", "example_sentence": "My name is Tom.", "difficulty": 2},
        {"word_number": current_count_ch1 + 9, "content": "How old are you", "phonetic": "haʊ əʊld ɑːr juː", "translation": "你几岁了", "example_sentence": "How old are you?", "difficulty": 2},
        {"word_number": current_count_ch1 + 10, "content": "I'm five years old", "phonetic": "aɪm faɪv jɪərz əʊld", "translation": "我五岁了", "example_sentence": "I'm five years old.", "difficulty": 2},
        {"word_number": current_count_ch1 + 11, "content": "Good luck", "phonetic": "ɡʊd lʌk", "translation": "祝你好运", "example_sentence": "Good luck!", "difficulty": 1},
        {"word_number": current_count_ch1 + 12, "content": "Happy birthday", "phonetic": "ˈhæpi ˈbɜːrθdeɪ", "translation": "生日快乐", "example_sentence": "Happy birthday to you!", "difficulty": 2},
        {"word_number": current_count_ch1 + 13, "content": "Merry Christmas", "phonetic": "ˈmeri ˈkrɪsməs", "translation": "圣诞快乐", "example_sentence": "Merry Christmas!", "difficulty": 2},
        {"word_number": current_count_ch1 + 14, "content": "Happy New Year", "phonetic": "ˈhæpi njuː jɪər", "translation": "新年快乐", "example_sentence": "Happy New Year!", "difficulty": 2},
        {"word_number": current_count_ch1 + 15, "content": "Have a nice day", "phonetic": "hæv ə naɪs deɪ", "translation": "祝你今天愉快", "example_sentence": "Have a nice day!", "difficulty": 2},
        {"word_number": current_count_ch1 + 16, "content": "See you later", "phonetic": "siː juː ˈleɪtər", "translation": "待会见", "example_sentence": "See you later!", "difficulty": 2},
        {"word_number": current_count_ch1 + 17, "content": "Take care", "phonetic": "teɪk keər", "translation": "保重", "example_sentence": "Take care!", "difficulty": 2},
        {"word_number": current_count_ch1 + 18, "content": "I love you", "phonetic": "aɪ lʌv juː", "translation": "我爱你", "example_sentence": "I love you, mom.", "difficulty": 1},
        {"word_number": current_count_ch1 + 19, "content": "Me too", "phonetic": "miː tuː", "translation": "我也是", "example_sentence": "I like apples. Me too!", "difficulty": 1},
        {"word_number": current_count_ch1 + 20, "content": "Let's go", "phonetic": "lets ɡəʊ", "translation": "我们走吧", "example_sentence": "Let's go to school!", "difficulty": 1},
        {"word_number": current_count_ch1 + 21, "content": "Hurry up", "phonetic": "ˈhʌri ʌp", "translation": "快点", "example_sentence": "Hurry up! We're late.", "difficulty": 2},
        {"word_number": current_count_ch1 + 22, "content": "Wait a minute", "phonetic": "weɪt ə ˈmɪnɪt", "translation": "等一下", "example_sentence": "Wait a minute, please.", "difficulty": 2},
    ]
    
    for word_data in new_words_chapter1:
        # 检查是否已存在
        existing = db.query(Word).filter(Word.chapter_id == chapter1.id, Word.content == word_data["content"]).first()
        if not existing:
            word = Word(chapter_id=chapter1.id, **word_data)
            db.add(word)
            added_count += 1
    
    # ============ 第二章：数字 - 扩展到100 ============
    new_words_chapter2 = [
        {"word_number": current_count_ch2 + 1, "content": "Eleven", "phonetic": "ɪˈlevn", "translation": "十一", "example_sentence": "I have eleven balloons.", "difficulty": 2},
        {"word_number": current_count_ch2 + 2, "content": "Twelve", "phonetic": "twelv", "translation": "十二", "example_sentence": "Twelve months in a year.", "difficulty": 2},
        {"word_number": current_count_ch2 + 3, "content": "Thirteen", "phonetic": "ˌθɜːrˈtiːn", "translation": "十三", "example_sentence": "Thirteen is my lucky number.", "difficulty": 2},
        {"word_number": current_count_ch2 + 4, "content": "Fourteen", "phonetic": "ˌfɔːrˈtiːn", "translation": "十四", "example_sentence": "I am fourteen years old.", "difficulty": 2},
        {"word_number": current_count_ch2 + 5, "content": "Fifteen", "phonetic": "ˌfɪfˈtiːn", "translation": "十五", "example_sentence": "Fifteen minutes break.", "difficulty": 2},
        {"word_number": current_count_ch2 + 6, "content": "Sixteen", "phonetic": "ˌsɪksˈtiːn", "translation": "十六", "example_sentence": "Sixteen candles.", "difficulty": 2},
        {"word_number": current_count_ch2 + 7, "content": "Seventeen", "phonetic": "ˌsevnˈtiːn", "translation": "十七", "example_sentence": "Seventeen students in class.", "difficulty": 3},
        {"word_number": current_count_ch2 + 8, "content": "Eighteen", "phonetic": "ˌeɪˈtiːn", "translation": "十八", "example_sentence": "I have eighteen toys.", "difficulty": 2},
        {"word_number": current_count_ch2 + 9, "content": "Nineteen", "phonetic": "ˌnaɪnˈtiːn", "translation": "十九", "example_sentence": "Nineteen apples.", "difficulty": 2},
        {"word_number": current_count_ch2 + 10, "content": "Twenty", "phonetic": "ˈtwenti", "translation": "二十", "example_sentence": "Twenty fingers and toes.", "difficulty": 2},
        {"word_number": current_count_ch2 + 11, "content": "Thirty", "phonetic": "ˈθɜːrti", "translation": "三十", "example_sentence": "Thirty days in September.", "difficulty": 2},
        {"word_number": current_count_ch2 + 12, "content": "Forty", "phonetic": "ˈfɔːrti", "translation": "四十", "example_sentence": "Forty winks.", "difficulty": 2},
        {"word_number": current_count_ch2 + 13, "content": "Fifty", "phonetic": "ˈfɪfti", "translation": "五十", "example_sentence": "Fifty cents.", "difficulty": 2},
        {"word_number": current_count_ch2 + 14, "content": "Sixty", "phonetic": "ˈsɪksti", "translation": "六十", "example_sentence": "Sixty seconds in a minute.", "difficulty": 2},
        {"word_number": current_count_ch2 + 15, "content": "Seventy", "phonetic": "ˈsevnti", "translation": "七十", "example_sentence": "Seventy years old.", "difficulty": 3},
        {"word_number": current_count_ch2 + 16, "content": "Eighty", "phonetic": "ˈeɪti", "translation": "八十", "example_sentence": "Eighty kilometers per hour.", "difficulty": 2},
        {"word_number": current_count_ch2 + 17, "content": "Ninety", "phonetic": "ˈnaɪnti", "translation": "九十", "example_sentence": "Ninety degrees.", "difficulty": 3},
        {"word_number": current_count_ch2 + 18, "content": "One hundred", "phonetic": "wʌn ˈhʌndrəd", "translation": "一百", "example_sentence": "One hundred dollars.", "difficulty": 3},
        {"word_number": current_count_ch2 + 19, "content": "First", "phonetic": "fɜːrst", "translation": "第一", "example_sentence": "I am the first.", "difficulty": 2},
        {"word_number": current_count_ch2 + 20, "content": "Second", "phonetic": "ˈsekənd", "translation": "第二", "example_sentence": "This is the second time.", "difficulty": 2},
        {"word_number": current_count_ch2 + 21, "content": "Third", "phonetic": "θɜːrd", "translation": "第三", "example_sentence": "I got third place.", "difficulty": 2},
        {"word_number": current_count_ch2 + 22, "content": "Zero", "phonetic": "ˈzɪərəʊ", "translation": "零", "example_sentence": "Zero degrees.", "difficulty": 1},
    ]
    
    for word_data in new_words_chapter2:
        existing = db.query(Word).filter(Word.chapter_id == chapter2.id, Word.content == word_data["content"]).first()
        if not existing:
            word = Word(chapter_id=chapter2.id, **word_data)
            db.add(word)
            added_count += 1
    
    # ============ 第三章：颜色 - 添加更多颜色和形状 ============
    new_words_chapter3 = [
        {"word_number": current_count_ch3 + 1, "content": "Gray", "phonetic": "ɡreɪ", "translation": "灰色", "example_sentence": "Gray clouds.", "difficulty": 1},
        {"word_number": current_count_ch3 + 2, "content": "Gold", "phonetic": "ɡəʊld", "translation": "金色", "example_sentence": "Gold medal.", "difficulty": 1},
        {"word_number": current_count_ch3 + 3, "content": "Silver", "phonetic": "ˈsɪlvər", "translation": "银色", "example_sentence": "Silver moon.", "difficulty": 2},
        {"word_number": current_count_ch3 + 4, "content": "Light blue", "phonetic": "laɪt bluː", "translation": "浅蓝色", "example_sentence": "Light blue sky.", "difficulty": 2},
        {"word_number": current_count_ch3 + 5, "content": "Dark green", "phonetic": "dɑːrk ɡriːn", "translation": "深绿色", "example_sentence": "Dark green forest.", "difficulty": 2},
        {"word_number": current_count_ch3 + 6, "content": "Circle", "phonetic": "ˈsɜːrkl", "translation": "圆形", "example_sentence": "Draw a circle.", "difficulty": 2},
        {"word_number": current_count_ch3 + 7, "content": "Square", "phonetic": "skwer", "translation": "正方形", "example_sentence": "A square box.", "difficulty": 2},
        {"word_number": current_count_ch3 + 8, "content": "Triangle", "phonetic": "ˈtraɪæŋɡl", "translation": "三角形", "example_sentence": "A triangle has three sides.", "difficulty": 2},
        {"word_number": current_count_ch3 + 9, "content": "Rectangle", "phonetic": "ˈrektæŋɡl", "translation": "长方形", "example_sentence": "A rectangle door.", "difficulty": 3},
        {"word_number": current_count_ch3 + 10, "content": "Star", "phonetic": "stɑːr", "translation": "星形", "example_sentence": "A star in the sky.", "difficulty": 1},
        {"word_number": current_count_ch3 + 11, "content": "Heart", "phonetic": "hɑːrt", "translation": "心形", "example_sentence": "I love heart shape.", "difficulty": 1},
        {"word_number": current_count_ch3 + 12, "content": "Big", "phonetic": "bɪɡ", "translation": "大的", "example_sentence": "A big house.", "difficulty": 1},
        {"word_number": current_count_ch3 + 13, "content": "Small", "phonetic": "smɔːl", "translation": "小的", "example_sentence": "A small cat.", "difficulty": 1},
        {"word_number": current_count_ch3 + 14, "content": "Long", "phonetic": "lɒŋ", "translation": "长的", "example_sentence": "Long hair.", "difficulty": 1},
        {"word_number": current_count_ch3 + 15, "content": "Short", "phonetic": "ʃɔːrt", "translation": "短的", "example_sentence": "Short pants.", "difficulty": 1},
        {"word_number": current_count_ch3 + 16, "content": "Tall", "phonetic": "tɔːl", "translation": "高的", "example_sentence": "A tall tree.", "difficulty": 1},
        {"word_number": current_count_ch3 + 17, "content": "Round", "phonetic": "raʊnd", "translation": "圆的", "example_sentence": "A round ball.", "difficulty": 1},
        {"word_number": current_count_ch3 + 18, "content": "Hot", "phonetic": "hɒt", "translation": "热的", "example_sentence": "Hot water.", "difficulty": 1},
        {"word_number": current_count_ch3 + 19, "content": "Cold", "phonetic": "kəʊld", "translation": "冷的", "example_sentence": "Cold ice cream.", "difficulty": 1},
        {"word_number": current_count_ch3 + 20, "content": "Warm", "phonetic": "wɔːrm", "translation": "温暖的", "example_sentence": "Warm sunshine.", "difficulty": 1},
        {"word_number": current_count_ch3 + 21, "content": "Cool", "phonetic": "kuːl", "translation": "凉爽的", "example_sentence": "Cool breeze.", "difficulty": 1},
        {"word_number": current_count_ch3 + 22, "content": "Soft", "phonetic": "sɒft", "translation": "柔软的", "example_sentence": "Soft pillow.", "difficulty": 1},
        {"word_number": current_count_ch3 + 23, "content": "Hard", "phonetic": "hɑːrd", "translation": "硬的", "example_sentence": "Hard stone.", "difficulty": 1},
    ]
    
    for word_data in new_words_chapter3:
        existing = db.query(Word).filter(Word.chapter_id == chapter3.id, Word.content == word_data["content"]).first()
        if not existing:
            word = Word(chapter_id=chapter3.id, **word_data)
            db.add(word)
            added_count += 1
    
    db.commit()
    
    # 统计最终数量
    final_count_ch1 = db.query(Word).filter(Word.chapter_id == chapter1.id).count()
    final_count_ch2 = db.query(Word).filter(Word.chapter_id == chapter2.id).count()
    final_count_ch3 = db.query(Word).filter(Word.chapter_id == chapter3.id).count()
    total = final_count_ch1 + final_count_ch2 + final_count_ch3
    
    print(f"\n✅ 成功添加 {added_count} 个新单词")
    print(f"📊 最终统计:")
    print(f"   - 第1章（问候语）: {final_count_ch1} 个单词")
    print(f"   - 第2章（数字）: {final_count_ch2} 个单词")
    print(f"   - 第3章（颜色和形状）: {final_count_ch3} 个单词")
    print(f"   - 总计: {total} 个单词")


if __name__ == "__main__":
    db = SessionLocal()
    try:
        add_more_words(db)
    except Exception as e:
        print(f"❌ 错误: {e}")
        db.rollback()
    finally:
        db.close()
