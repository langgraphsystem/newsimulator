# text_processing.py
import nltk
nltk.download('punkt', quiet=True)

# дальше твой остальной код...



from langdetect import detect, LangDetectException
import nltk
import spacy
from bs4 import BeautifulSoup
from sklearn.feature_extraction.text import TfidfVectorizer
from collections import Counter
import re
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
from gensim import corpora, models

# Для nltk и spacy нужно один раз скачать языковые модели
nltk.download('punkt', quiet=True)
nlp = spacy.load("en_core_web_sm")
analyzer = SentimentIntensityAnalyzer()

def detect_language(text):
    """Определяет язык текста."""
    try:
        return detect(text)
    except LangDetectException:
        return "unknown"

def split_sentences(text):
    """Разбивает текст на предложения."""
    return nltk.sent_tokenize(text)

def is_text_complete(text):
    """Проверяет завершённость текста: есть ли точка, подлежащее и глагол."""
    if not text.strip().endswith('.'):
        return False
    doc = nlp(text)
    has_subject = any(tok.dep_ == "nsubj" for tok in doc)
    has_verb = any(tok.pos_ == "VERB" for tok in doc)
    return has_subject and has_verb

def clean_html(text):
    """Очищает текст от HTML-тегов и лишних пробелов."""
    clean = BeautifulSoup(text, "html.parser").get_text()
    return ' '.join(clean.replace('\n', ' ').split())

def extract_entities(text):
    """Возвращает список сущностей (имя, тип), например: [("Joe Biden", "PERSON"), ...]."""
    doc = nlp(text)
    return [(ent.text, ent.label_) for ent in doc.ents]

def extract_keywords(text, top_n=10):
    """Выделяет top_n ключевых слов из текста (TF-IDF)."""
    vectorizer = TfidfVectorizer(stop_words='english', max_features=top_n)
    X = vectorizer.fit_transform([text])
    return vectorizer.get_feature_names_out().tolist()

def word_frequency(text, top_n=10):
    """Возвращает top_n самых частых слов."""
    words = re.findall(r'\w+', text.lower())
    counter = Counter(words)
    return counter.most_common(top_n)

def categorize_text(text):
    """Простая категоризация по ключевым словам."""
    text = text.lower()
    if 'football' in text or 'nfl' in text or 'dolphins' in text:
        return 'sports'
    elif 'election' in text or 'president' in text:
        return 'politics'
    elif 'stock' in text or 'market' in text or 'investment' in text:
        return 'finance'
    elif 'technology' in text or 'startup' in text or 'ai' in text:
        return 'technology'
    else:
        return 'other'

def analyze_sentiment(text):
    """Анализ тональности: возвращает 'positive', 'negative', 'neutral' и compound-оценку."""
    score = analyzer.polarity_scores(text)
    compound = score['compound']
    if compound >= 0.05:
        sentiment = 'positive'
    elif compound <= -0.05:
        sentiment = 'negative'
    else:
        sentiment = 'neutral'
    return {'sentiment': sentiment, 'score': compound}

def extract_topics(text, num_topics=2):
    """Находит темы (ключевые слова для 1-2 тем) в тексте."""
    tokens = [w for w in re.findall(r'\w+', text.lower()) if len(w) > 3]
    if not tokens:
        return []
    dictionary = corpora.Dictionary([tokens])
    corpus = [dictionary.doc2bow(tokens)]
    if len(dictionary) == 0 or len(corpus) == 0:
        return []
    lda = models.LdaModel(corpus, num_topics=num_topics, id2word=dictionary, passes=5)
    topics = lda.print_topics(num_topics=num_topics, num_words=4)
    return [t[1] for t in topics]

def process_text(text):
    """Возвращает словарь с результатами всех анализов для одного текста."""
    # Можно здесь добавить clean_html(text) если у тебя тексты бывают с HTML
    return {
        "language": detect_language(text),
        "sentences": split_sentences(text),
        "is_complete": is_text_complete(text),
        "entities": extract_entities(text),
        "keywords": extract_keywords(text),
        "word_freq": word_frequency(text),
        "category": categorize_text(text),
        "sentiment": analyze_sentiment(text),
        "topics": extract_topics(text),
    }