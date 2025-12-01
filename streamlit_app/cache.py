"""
Redis caching layer for query results
Provides significant performance improvements for repeated queries
"""

import redis
import json
import hashlib
from typing import Optional, Tuple, List, Dict
import os
from dotenv import load_dotenv

load_dotenv()


class QueryCache:
    """Redis-based cache for query results."""

    def __init__(self):
        """Initialize Redis connection."""
        self.redis_host = os.getenv("REDIS_HOST", "redis")
        self.redis_port = int(os.getenv("REDIS_PORT", 6379))
        self.default_ttl = int(os.getenv("CACHE_TTL", 3600))  # 1 hour default

        try:
            self.client = redis.Redis(
                host=self.redis_host,
                port=self.redis_port,
                decode_responses=True,
                socket_connect_timeout=2,
                socket_timeout=2
            )
            # Test connection
            self.client.ping()
            self.enabled = True
        except (redis.ConnectionError, redis.TimeoutError):
            self.enabled = False
            self.client = None

    def _generate_cache_key(self, query: str, k: int) -> str:
        """
        Generate a cache key from query and k parameter.

        Args:
            query: User query
            k: Number of results

        Returns:
            Cache key (hash of query + k)
        """
        key_data = f"{query.lower().strip()}:{k}"
        hash_key = hashlib.md5(key_data.encode()).hexdigest()
        return f"query:{hash_key}"

    def get(self, query: str, k: int) -> Optional[Dict]:
        """
        Get cached query result.

        Args:
            query: User query
            k: Number of results

        Returns:
            Cached result or None if not found/expired
        """
        if not self.enabled:
            return None

        try:
            cache_key = self._generate_cache_key(query, k)
            cached_data = self.client.get(cache_key)

            if cached_data:
                return json.loads(cached_data)

            return None

        except (redis.ConnectionError, redis.TimeoutError, json.JSONDecodeError):
            return None

    def set(self, query: str, k: int, result: Dict, ttl: Optional[int] = None):
        """
        Store query result in cache.

        Args:
            query: User query
            k: Number of results
            result: Result to cache (must be JSON-serializable)
            ttl: Time to live in seconds (default: 1 hour)
        """
        if not self.enabled:
            return

        try:
            cache_key = self._generate_cache_key(query, k)
            ttl = ttl or self.default_ttl

            # Store with expiration
            self.client.setex(
                cache_key,
                ttl,
                json.dumps(result)
            )

        except (redis.ConnectionError, redis.TimeoutError, TypeError):
            # Silently fail - caching is not critical
            pass

    def invalidate_all(self):
        """Clear all cached queries."""
        if not self.enabled:
            return

        try:
            # Find all query keys
            keys = self.client.keys("query:*")
            if keys:
                self.client.delete(*keys)
        except (redis.ConnectionError, redis.TimeoutError):
            pass

    def get_stats(self) -> Dict:
        """
        Get cache statistics.

        Returns:
            Dictionary with cache stats
        """
        if not self.enabled:
            return {
                "enabled": False,
                "total_keys": 0,
                "memory_used": "0 MB"
            }

        try:
            info = self.client.info("stats")
            memory_info = self.client.info("memory")

            return {
                "enabled": True,
                "total_keys": self.client.dbsize(),
                "hits": info.get("keyspace_hits", 0),
                "misses": info.get("keyspace_misses", 0),
                "memory_used": f"{memory_info.get('used_memory_human', '0')}",
            }

        except (redis.ConnectionError, redis.TimeoutError):
            return {
                "enabled": False,
                "error": "Connection failed"
            }


# Global cache instance
_cache_instance = None


def get_cache() -> QueryCache:
    """Get or create the global cache instance."""
    global _cache_instance
    if _cache_instance is None:
        _cache_instance = QueryCache()
    return _cache_instance
