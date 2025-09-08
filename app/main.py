from opensearchpy import OpenSearch, RequestsHttpConnection
from fastapi import FastAPI, Query
from typing import List, Optional
import json
import random

app = FastAPI(title="OpenSearch Search API")

OPENSEARCH_HOST = "opensearch"
OPENSEARCH_PORT = 9200
INDEX_NAME = "documents_index"

CONTENT_TYPES = ["article", "news", "blog", "tutorial"]


def get_opensearch_client():
    return OpenSearch(
        hosts=[{'host': OPENSEARCH_HOST, 'port': OPENSEARCH_PORT}],
        http_compress=True,
        http_auth=('admin', 'admin'),
        use_ssl=False,
        verify_certs=False,
        connection_class=RequestsHttpConnection
    )


def create_index():
    client = get_opensearch_client()

    index_body = {
        "settings": {
            "index": {
                "number_of_shards": 1,
                "number_of_replicas": 0
            }
        },
        "mappings": {
            "properties": {
                "title": {
                    "type": "text",
                    "analyzer": "standard"
                },
                "content": {
                    "type": "text",
                    "analyzer": "standard"
                },
                "content_type": {
                    "type": "keyword"
                }
            }
        }
    }

    if not client.indices.exists(index=INDEX_NAME):
        client.indices.create(index=INDEX_NAME, body=index_body)
        print(f"Index '{INDEX_NAME}' created successfully")


def generate_sample_data():
    sample_data = [
        {
            "title": "Introduction to Python Programming",
            "content": "Python is a high-level programming language known for its simplicity and readability. It's widely used in web development, data science, and automation.",
            "content_type": "tutorial"
        },
        {
            "title": "Latest Technology News",
            "content": "The tech industry is rapidly evolving with new advancements in artificial intelligence and machine learning. Companies are investing heavily in these technologies.",
            "content_type": "news"
        },
        {
            "title": "Web Development Best Practices",
            "content": "Modern web development requires understanding of multiple technologies including HTML, CSS, JavaScript, and various frameworks like React and Vue.",
            "content_type": "article"
        },
        {
            "title": "My Journey with Docker",
            "content": "Docker has revolutionized the way we deploy applications. Containerization makes it easy to maintain consistent environments across development and production.",
            "content_type": "blog"
        },
        {
            "title": "Data Analysis with Pandas",
            "content": "Pandas is a powerful Python library for data manipulation and analysis. It provides data structures and operations for manipulating numerical tables and time series.",
            "content_type": "tutorial"
        }
    ]
    return sample_data


def load_data_to_index():
    client = get_opensearch_client()
    sample_data = generate_sample_data()

    for i, doc in enumerate(sample_data):
        client.index(
            index=INDEX_NAME,
            body=doc,
            id=i + 1,
            refresh=True
        )

    print(f"Loaded {len(sample_data)} documents to index")


def search_documents(keyword: str, content_type: Optional[str] = None):
    client = get_opensearch_client()

    query = {
        "bool": {
            "should": [
                {"match": {"title": keyword}},
                {"match": {"content": keyword}}
            ],
            "minimum_should_match": 1
        }
    }

    if content_type:
        query["bool"]["filter"] = [{"term": {"content_type": content_type}}]

    search_body = {
        "query": query,
        "_source": ["title", "content"]
    }

    response = client.search(
        index=INDEX_NAME,
        body=search_body
    )

    results = []
    for hit in response['hits']['hits']:
        source = hit['_source']
        snippet = source['content'][:50] + '...' if len(source['content']) > 50 else source['content']

        results.append({
            "title": source['title'],
            "snippet": snippet,
            "content_type": source.get('content_type', ''),
            "score": hit['_score']
        })

    return results


@app.on_event("startup")
async def startup_event():
    try:
        create_index()
        load_data_to_index()
        print("Application started successfully")
    except Exception as e:
        print(f"Error during startup: {e}")


@app.get("/")
async def root():
    return {"message": "OpenSearch Search API"}


@app.get("/search")
async def search(
        q: str = Query(..., description="Search keyword"),
        content_type: str = Query(None, description="Filter by content type")
):
    try:
        results = search_documents(q, content_type)
        return {
            "query": q,
            "content_type_filter": content_type,
            "results": results,
            "total_results": len(results)
        }
    except Exception as e:
        return {"error": str(e)}


@app.get("/content-types")
async def get_content_types():
    return {"content_types": CONTENT_TYPES}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
