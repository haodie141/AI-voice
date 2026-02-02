"""
初始化口语陪练课程数据
"""
from sqlalchemy.orm import Session
from app.model.oral_course import Course, Chapter, Word
from app.database import SessionLocal


def init_demo_course(db: Session):
    """初始化演示课程数据"""
    
    # 检查是否已存在课程
    existing_course = db.query(Course).filter(Course.name == "儿童英语入门").first()
    if existing_course:
        print("课程已存在，跳过初始化")
        return
    
    # 创建课程
    course = Course(
        name="儿童英语入门",
        description="适合 3-6 岁儿童的英语启蒙课程",
        level="beginner",
        is_active=True
    )
    db.add(course)
    db.flush()
    
    # 第一章：问候语
    chapter1 = Chapter(
        course_id=course.id,
        chapter_number=1,
        name="问候语",
        description="学习基本的英语问候用语",
        is_active=True
    )
    db.add(chapter1)
    db.flush()
    
    # 第一章的单词
    words_chapter1 = [
        {
            "word_number": 1,
            "content": "Hello",
            "phonetic": "həˈləʊ",
            "translation": "你好",
            "example_sentence": "Hello! How are you?",
            "difficulty": 1
        },
        {
            "word_number": 2,
            "content": "Hi",
            "phonetic": "haɪ",
            "translation": "嗨",
            "example_sentence": "Hi! Nice to meet you.",
            "difficulty": 1
        },
        {
            "word_number": 3,
            "content": "Good morning",
            "phonetic": "ɡʊd ˈmɔːnɪŋ",
            "translation": "早上好",
            "example_sentence": "Good morning, teacher!",
            "difficulty": 1
        },
        {
            "word_number": 4,
            "content": "Good afternoon",
            "phonetic": "ɡʊd ˌɑːftəˈnuːn",
            "translation": "下午好",
            "example_sentence": "Good afternoon, everyone!",
            "difficulty": 1
        },
        {
            "word_number": 5,
            "content": "Good night",
            "phonetic": "ɡʊd naɪt",
            "translation": "晚安",
            "example_sentence": "Good night, mom!",
            "difficulty": 1
        },
        {
            "word_number": 6,
            "content": "Goodbye",
            "phonetic": "ɡʊdˈbaɪ",
            "translation": "再见",
            "example_sentence": "Goodbye! See you tomorrow.",
            "difficulty": 1
        },
        {
            "word_number": 7,
            "content": "Thank you",
            "phonetic": "θæŋk juː",
            "translation": "谢谢你",
            "example_sentence": "Thank you for your help!",
            "difficulty": 1
        },
        {
            "word_number": 8,
            "content": "You're welcome",
            "phonetic": "jɔːr ˈwelkəm",
            "translation": "不客气",
            "example_sentence": "You're welcome! Anytime.",
            "difficulty": 1
        }
    ]
    
    for word_data in words_chapter1:
        word = Word(chapter_id=chapter1.id, **word_data)
        db.add(word)
    
    # 第二章：数字
    chapter2 = Chapter(
        course_id=course.id,
        chapter_number=2,
        name="数字 1-10",
        description="学习英语数字 1 到 10",
        is_active=True
    )
    db.add(chapter2)
    db.flush()
    
    # 第二章的单词
    words_chapter2 = [
        {
            "word_number": 1,
            "content": "One",
            "phonetic": "wʌn",
            "translation": "一",
            "example_sentence": "I have one apple.",
            "difficulty": 1
        },
        {
            "word_number": 2,
            "content": "Two",
            "phonetic": "tuː",
            "translation": "二",
            "example_sentence": "I see two birds.",
            "difficulty": 1
        },
        {
            "word_number": 3,
            "content": "Three",
            "phonetic": "θriː",
            "translation": "三",
            "example_sentence": "Three little pigs.",
            "difficulty": 1
        },
        {
            "word_number": 4,
            "content": "Four",
            "phonetic": "fɔːr",
            "translation": "四",
            "example_sentence": "I am four years old.",
            "difficulty": 1
        },
        {
            "word_number": 5,
            "content": "Five",
            "phonetic": "faɪv",
            "translation": "五",
            "example_sentence": "Five fingers on my hand.",
            "difficulty": 1
        },
        {
            "word_number": 6,
            "content": "Six",
            "phonetic": "sɪks",
            "translation": "六",
            "example_sentence": "Six colorful crayons.",
            "difficulty": 2
        },
        {
            "word_number": 7,
            "content": "Seven",
            "phonetic": "ˈsevn",
            "translation": "七",
            "example_sentence": "Seven days in a week.",
            "difficulty": 2
        },
        {
            "word_number": 8,
            "content": "Eight",
            "phonetic": "eɪt",
            "translation": "八",
            "example_sentence": "Eight legs on a spider.",
            "difficulty": 2
        },
        {
            "word_number": 9,
            "content": "Nine",
            "phonetic": "naɪn",
            "translation": "九",
            "example_sentence": "Nine o'clock bedtime.",
            "difficulty": 2
        },
        {
            "word_number": 10,
            "content": "Ten",
            "phonetic": "ten",
            "translation": "十",
            "example_sentence": "Ten little fingers.",
            "difficulty": 2
        }
    ]
    
    for word_data in words_chapter2:
        word = Word(chapter_id=chapter2.id, **word_data)
        db.add(word)
    
    # 第三章：颜色
    chapter3 = Chapter(
        course_id=course.id,
        chapter_number=3,
        name="颜色",
        description="学习常见的颜色单词",
        is_active=True
    )
    db.add(chapter3)
    db.flush()
    
    # 第三章的单词
    words_chapter3 = [
        {
            "word_number": 1,
            "content": "Red",
            "phonetic": "red",
            "translation": "红色",
            "example_sentence": "I like red apples.",
            "difficulty": 1
        },
        {
            "word_number": 2,
            "content": "Blue",
            "phonetic": "bluː",
            "translation": "蓝色",
            "example_sentence": "The sky is blue.",
            "difficulty": 1
        },
        {
            "word_number": 3,
            "content": "Yellow",
            "phonetic": "ˈjeləʊ",
            "translation": "黄色",
            "example_sentence": "Yellow banana.",
            "difficulty": 1
        },
        {
            "word_number": 4,
            "content": "Green",
            "phonetic": "ɡriːn",
            "translation": "绿色",
            "example_sentence": "Green grass.",
            "difficulty": 1
        },
        {
            "word_number": 5,
            "content": "Orange",
            "phonetic": "ˈɒrɪndʒ",
            "translation": "橙色",
            "example_sentence": "Orange juice.",
            "difficulty": 2
        },
        {
            "word_number": 6,
            "content": "Purple",
            "phonetic": "ˈpɜːrpl",
            "translation": "紫色",
            "example_sentence": "Purple grapes.",
            "difficulty": 2
        },
        {
            "word_number": 7,
            "content": "Pink",
            "phonetic": "pɪŋk",
            "translation": "粉色",
            "example_sentence": "Pink flowers.",
            "difficulty": 2
        },
        {
            "word_number": 8,
            "content": "Black",
            "phonetic": "blæk",
            "translation": "黑色",
            "example_sentence": "Black cat.",
            "difficulty": 1
        },
        {
            "word_number": 9,
            "content": "White",
            "phonetic": "waɪt",
            "translation": "白色",
            "example_sentence": "White snow.",
            "difficulty": 1
        },
        {
            "word_number": 10,
            "content": "Brown",
            "phonetic": "braʊn",
            "translation": "棕色",
            "example_sentence": "Brown bear.",
            "difficulty": 2
        }
    ]
    
    for word_data in words_chapter3:
        word = Word(chapter_id=chapter3.id, **word_data)
        db.add(word)
    
    db.commit()
    print(f"✅ 成功初始化课程: {course.name}")
    print(f"   - 章节数: 3")
    print(f"   - 总单词数: {len(words_chapter1) + len(words_chapter2) + len(words_chapter3)}")


if __name__ == "__main__":
    db = SessionLocal()
    try:
        init_demo_course(db)
    finally:
        db.close()
