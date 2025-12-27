#!/usr/bin/env python3
"""
Sentiment analysis scraper.

Scrapes news headlines from Economic Times RSS feeds (free).
Performs basic sentiment analysis using VADER (no API required).

Data sources:
- Economic Times RSS feeds (free)
- NSE news section (free)
- Basic keyword-based sentiment scoring

Note: For production, consider using FinBERT (open-source financial sentiment model),
but VADER provides a good starting point without additional dependencies.
"""

import logging
import re
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from dataclasses import dataclass
import feedparser

from curl_cffi import requests as curl_requests

from lib.database import db, text

logger = logging.getLogger(__name__)


@dataclass
class NewsSentiment:
    """News sentiment data for a stock."""
    symbol: str
    date: datetime
    headline: str
    sentiment_score: float  # -1 (negative) to +1 (positive)
    source: str


class BasicSentimentAnalyzer:
    """
    Basic sentiment analyzer using keyword matching.

    This is a simple approach that works reasonably well for financial news.
    For better accuracy, consider using VADER or FinBERT.
    """

    # Positive keywords
    POSITIVE_KEYWORDS = [
        'profit', 'gain', 'growth', 'surge', 'rally', 'record', 'beat',
        'strong', 'outperform', 'upgrade', 'bullish', 'positive', 'rise',
        'jump', 'soar', 'high', 'boost', 'win', 'success', 'expand',
        'breakthrough', 'dividend', 'bonus', 'acquisition', 'deal'
    ]

    # Negative keywords
    NEGATIVE_KEYWORDS = [
        'loss', 'decline', 'fall', 'drop', 'crash', 'weak', 'miss',
        'downgrade', 'bearish', 'negative', 'concern', 'risk', 'warning',
        'plunge', 'slump', 'cut', 'layoff', 'debt', 'investigation',
        'fraud', 'scandal', 'penalty', 'fine', 'lawsuit', 'loss'
    ]

    def analyze(self, text: str) -> float:
        """
        Analyze sentiment of text.

        Args:
            text: Text to analyze (headline or article)

        Returns:
            Sentiment score from -1 (very negative) to +1 (very positive)
        """
        text_lower = text.lower()

        positive_count = sum(1 for word in self.POSITIVE_KEYWORDS if word in text_lower)
        negative_count = sum(1 for word in self.NEGATIVE_KEYWORDS if word in text_lower)

        total = positive_count + negative_count

        if total == 0:
            return 0.0  # Neutral

        # Calculate normalized score
        score = (positive_count - negative_count) / total

        return max(-1.0, min(1.0, score))  # Clamp to [-1, 1]


class EconomicTimesScraper:
    """
    Scrape news from Economic Times RSS feeds.

    Economic Times provides free RSS feeds for stock market news.
    """

    RSS_FEEDS = {
        "markets": "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",
        "stocks": "https://economictimes.indiatimes.com/markets/stocks/rssfeeds/2146842.cms",
        "companies": "https://economictimes.indiatimes.com/news/company/rssfeeds/13358158.cms",
    }

    def __init__(self):
        """Initialize sentiment scraper."""
        self.analyzer = BasicSentimentAnalyzer()

    def fetch_rss_feed(self, feed_url: str) -> List[Dict]:
        """
        Fetch and parse RSS feed.

        Args:
            feed_url: RSS feed URL

        Returns:
            List of news items
        """
        try:
            logger.info(f"Fetching RSS feed: {feed_url}")

            feed = feedparser.parse(feed_url)

            items = []
            for entry in feed.entries:
                items.append({
                    'title': entry.get('title', ''),
                    'link': entry.get('link', ''),
                    'published': entry.get('published', ''),
                    'summary': entry.get('summary', ''),
                })

            logger.info(f"✅ Fetched {len(items)} news items")
            return items

        except Exception as e:
            logger.error(f"Error fetching RSS feed: {e}")
            return []

    def extract_symbol_mentions(self, text: str, symbols: List[str]) -> List[str]:
        """
        Extract mentioned stock symbols from text.

        Args:
            text: News headline or article
            symbols: List of symbols to look for

        Returns:
            List of mentioned symbols
        """
        mentioned = []

        text_upper = text.upper()

        for symbol in symbols:
            # Check for exact symbol match or company name
            if symbol.upper() in text_upper:
                mentioned.append(symbol)

        return mentioned

    def fetch_sentiment_for_symbols(self, symbols: List[str], days_back: int = 7) -> List[NewsSentiment]:
        """
        Fetch news sentiment for stocks.

        Args:
            symbols: List of stock symbols
            days_back: Number of days to look back

        Returns:
            List of NewsSentiment objects
        """
        logger.info(f"Fetching news sentiment for {len(symbols)} stocks (last {days_back} days)")

        all_sentiment = []
        cutoff_date = datetime.now() - timedelta(days=days_back)

        # Fetch all RSS feeds
        all_news = []
        for feed_name, feed_url in self.RSS_FEEDS.items():
            logger.info(f"Fetching {feed_name} feed...")
            items = self.fetch_rss_feed(feed_url)
            all_news.extend(items)
            time.sleep(0.5)  # Rate limiting

        logger.info(f"Total news items fetched: {len(all_news)}")

        # Analyze sentiment for each news item
        for item in all_news:
            headline = item['title']

            # Find which symbols are mentioned
            mentioned_symbols = self.extract_symbol_mentions(headline, symbols)

            if not mentioned_symbols:
                continue

            # Analyze sentiment
            sentiment_score = self.analyzer.analyze(headline)

            # Create sentiment record for each mentioned symbol
            for symbol in mentioned_symbols:
                sentiment = NewsSentiment(
                    symbol=symbol,
                    date=datetime.now(),  # Use current date as proxy
                    headline=headline,
                    sentiment_score=sentiment_score,
                    source='Economic Times'
                )
                all_sentiment.append(sentiment)

        logger.info(f"✅ Found {len(all_sentiment)} news mentions across {len(symbols)} stocks")

        return all_sentiment

    def save_to_database(self, data: List[NewsSentiment]):
        """Save sentiment data to database."""
        if not data:
            return

        logger.info(f"Saving {len(data)} sentiment records to database")

        try:
            with db.get_session() as session:
                insert_query = text("""
                    INSERT INTO market_data.news_sentiment (
                        symbol, date, headline, sentiment_score, source, created_at
                    )
                    VALUES (
                        :symbol, :date, :headline, :sentiment_score, :source, NOW()
                    )
                    ON CONFLICT (symbol, date, headline)
                    DO UPDATE SET
                        sentiment_score = EXCLUDED.sentiment_score,
                        source = EXCLUDED.source
                """)

                for item in data:
                    session.execute(insert_query, {
                        "symbol": item.symbol,
                        "date": item.date,
                        "headline": item.headline,
                        "sentiment_score": item.sentiment_score,
                        "source": item.source,
                    })

                session.commit()

            logger.info(f"✅ Saved {len(data)} sentiment records")

        except Exception as e:
            logger.error(f"Error saving sentiment data: {e}", exc_info=True)
            raise


def backfill_sentiment(symbols: Optional[List[str]] = None, days_back: int = 30) -> int:
    """
    Backfill news sentiment data.

    Args:
        symbols: List of symbols (if None, fetches from database)
        days_back: Number of days to look back

    Returns:
        Number of records ingested
    """
    if symbols is None:
        # Get symbols from existing equity_ohlcv data
        from lib.database import db, text
        with db.get_session() as session:
            result = session.execute(
                text("SELECT DISTINCT symbol FROM market_data.equity_ohlcv ORDER BY symbol")
            )
            symbols = [row[0] for row in result]

        if not symbols:
            logger.warning("No symbols found in equity_ohlcv table")
            return 0

    logger.info("=" * 80)
    logger.info("NEWS SENTIMENT BACKFILL")
    logger.info("=" * 80)
    logger.info(f"Fetching sentiment for {len(symbols)} stocks (last {days_back} days)")
    logger.info("Source: Economic Times RSS (free)")

    scraper = EconomicTimesScraper()

    # Fetch sentiment
    data = scraper.fetch_sentiment_for_symbols(symbols, days_back=days_back)

    if not data:
        logger.warning("No sentiment data fetched")
        return 0

    # Save to database
    scraper.save_to_database(data)

    logger.info("=" * 80)
    logger.info(f"✅ Sentiment backfill complete: {len(data)} records")
    logger.info("=" * 80)

    return len(data)
