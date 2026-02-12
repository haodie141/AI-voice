"""
口语陪练课程管理数据模型
"""
from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, ForeignKey, Float, JSON
from sqlalchemy.orm import relationship
from datetime import datetime
from app.database import Base


class Course(Base):
    """课程表"""
    __tablename__ = "oral_courses"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False, comment="课程名称")
    description = Column(Text, comment="课程描述")
    level = Column(String(20), comment="难度等级: beginner, intermediate, advanced")
    is_active = Column(Boolean, default=True, comment="是否启用")
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # 关系
    chapters = relationship("Chapter", back_populates="course", cascade="all, delete-orphan")


class Chapter(Base):
    """章节表"""
    __tablename__ = "oral_chapters"
    
    id = Column(Integer, primary_key=True, index=True)
    course_id = Column(Integer, ForeignKey("oral_courses.id"), nullable=False)
    chapter_number = Column(Integer, nullable=False, comment="章节序号")
    name = Column(String(100), nullable=False, comment="章节名称")
    description = Column(Text, comment="章节描述")
    is_active = Column(Boolean, default=True, comment="是否启用")
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # 关系
    course = relationship("Course", back_populates="chapters")
    words = relationship("Word", back_populates="chapter", cascade="all, delete-orphan")


class Word(Base):
    """单词/句子表"""
    __tablename__ = "oral_words"
    
    id = Column(Integer, primary_key=True, index=True)
    chapter_id = Column(Integer, ForeignKey("oral_chapters.id"), nullable=False)
    word_number = Column(Integer, nullable=False, comment="单词序号")
    content = Column(String(200), nullable=False, comment="单词或句子内容")
    phonetic = Column(String(100), comment="音标")
    translation = Column(String(200), comment="中文翻译")
    example_sentence = Column(Text, comment="例句")
    difficulty = Column(Integer, default=1, comment="难度等级 1-5")
    last_practice_score = Column(Float, comment="最近一次练习分数")
    last_practice_time = Column(DateTime, comment="最近一次练习时间")
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # 关系
    chapter = relationship("Chapter", back_populates="words")


class UserProgress(Base):
    """用户学习进度表"""
    __tablename__ = "oral_user_progress"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String(100), nullable=False, index=True, comment="用户ID")
    course_id = Column(Integer, ForeignKey("oral_courses.id"), nullable=False)
    current_chapter_id = Column(Integer, ForeignKey("oral_chapters.id"), comment="当前学习章节")
    current_word_index = Column(Integer, default=0, comment="当前学习单词索引")
    total_words_learned = Column(Integer, default=0, comment="总共学习单词数")
    total_practice_time = Column(Integer, default=0, comment="总练习时长（秒）")
    last_practice_at = Column(DateTime, comment="最后练习时间")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class PracticeRecord(Base):
    """练习记录表"""
    __tablename__ = "oral_practice_records"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String(100), nullable=False, index=True, comment="用户ID")
    task_id = Column(String(100), nullable=False, unique=True, comment="通话任务ID")
    course_id = Column(Integer, ForeignKey("oral_courses.id"))
    chapter_id = Column(Integer, ForeignKey("oral_chapters.id"))
    
    # 通话信息
    duration = Column(Integer, comment="通话时长（秒）")
    start_time = Column(DateTime, nullable=False, comment="开始时间")
    end_time = Column(DateTime, comment="结束时间")
    
    # 学习内容
    words_practiced = Column(JSON, comment="练习的单词列表")
    words_correct = Column(JSON, comment="正确的单词列表")
    words_wrong = Column(JSON, comment="错误的单词列表")
    
    # 评分统计
    total_words = Column(Integer, default=0, comment="总单词数")
    correct_count = Column(Integer, default=0, comment="正确数量")
    wrong_count = Column(Integer, default=0, comment="错误数量")
    average_score = Column(Float, default=0.0, comment="平均分数")
    
    # AI 摘要
    summary = Column(Text, comment="AI 生成的学习摘要")
    topics = Column(JSON, comment="对话主题列表")
    
    # 对话记录
    conversation_log = Column(JSON, comment="完整对话记录")
    
    created_at = Column(DateTime, default=datetime.utcnow)


class WordMistake(Base):
    """单词错误记录表"""
    __tablename__ = "oral_word_mistakes"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String(100), nullable=False, index=True, comment="用户ID")
    word_id = Column(Integer, ForeignKey("oral_words.id"), nullable=False)
    practice_record_id = Column(Integer, ForeignKey("oral_practice_records.id"))
    
    # 错误详情
    user_input = Column(String(200), comment="用户输入")
    expected_text = Column(String(200), comment="期望文本")
    score = Column(Float, comment="得分")
    mistake_type = Column(String(50), comment="错误类型: pronunciation, missing, wrong")
    
    # 统计
    mistake_count = Column(Integer, default=1, comment="错误次数")
    last_mistake_at = Column(DateTime, default=datetime.utcnow, comment="最后错误时间")
    
    created_at = Column(DateTime, default=datetime.utcnow)
