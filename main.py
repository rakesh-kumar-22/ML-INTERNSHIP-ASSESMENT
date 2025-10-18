import os
import argparse
import requests
from dotenv import load_dotenv
import yaml
from src.retriever.web_scraper import WebScraper
from src.retriever.vector_store import MultimodalVectorStore
from src.embedder.multimodal_embedder import MultimodalEmbedder
from src.generator.rag_generator import RAGGenerator
from src.utils.logger import get_logger
from src.utils.helpers import chunk_text

load_dotenv()
logger = get_logger(__name__)

def load_config():
    with open("config/settings.yaml") as f:
        return yaml.safe_load(f)

def download_image(img_url: str, cache_dir: str = "data/cache") -> str:
    """Download image and return local path"""
    try:
        img_name = os.path.basename(img_url.split('?')[0]) or "image.jpg"
        img_path = os.path.join(cache_dir, img_name)
        os.makedirs(cache_dir, exist_ok=True)
        
        response = requests.get(img_url, timeout=10)
        response.raise_for_status()
        
        with open(img_path, 'wb') as f:
            f.write(response.content)
        
        return img_path
    except Exception as e:
        logger.warning(f"Failed to download {img_url}: {e}")
        return None

def main():
    parser = argparse.ArgumentParser(description="Multimodal RAG System")
    parser.add_argument("--query", type=str, required=True, help="User question")
    parser.add_argument("--url", type=str, required=True, help="Website URL to scrape")
    parser.add_argument("--max-images", type=int, default=5, help="Max images to process")
    args = parser.parse_args()

    config = load_config()
    
    # Initialize components
    logger.info("Initializing multimodal RAG system...")
    embedder = MultimodalEmbedder()
    scraper = WebScraper(
        use_selenium=config["web"]["use_selenium"],
        timeout=config["web"]["timeout"]
    )
    vector_store = MultimodalVectorStore(embedder)
    generator = RAGGenerator(model=config["generation"]["model"])

    # Scrape website for text and images
    logger.info(f"Scraping website: {args.url}")
    scraped_data = scraper.scrape(args.url)
    
    if not scraped_data["text"] and not scraped_data["images"]:
        logger.error("No content found on the website")
        return

    documents = []
    
    # Process text content
    if scraped_data["text"]:
        logger.info("Processing text content...")
        text_chunks = chunk_text(
            scraped_data["text"], 
            chunk_size=config["retrieval"]["chunk_size"],
            overlap=config["retrieval"]["chunk_overlap"]
        )
        
        for i, chunk in enumerate(text_chunks):
            documents.append({
                "type": "text",
                "content": chunk,
                "source": f"{args.url}#text-chunk-{i+1}"
            })
    
    # Process images
    if scraped_data["images"]:
        logger.info(f"Processing {min(len(scraped_data['images']), args.max_images)} images...")
        
        for i, img_url in enumerate(scraped_data["images"][:args.max_images]):
            img_path = download_image(img_url)
            if img_path:
                documents.append({
                    "type": "image",
                    "content": img_path,
                    "source": img_url
                })
    
    if not documents:
        logger.error("No documents to process")
        return

    # Index all documents
    logger.info(f"Indexing {len(documents)} documents...")
    vector_store.add_documents(documents)

    # Retrieve relevant context
    logger.info("Retrieving relevant context...")
    contexts = vector_store.search(args.query, k=min(5, len(documents)))

    # Generate response
    logger.info("Generating response...")
    answer = generator.generate(args.query, contexts)
    
    # Display results
    print("\n" + "="*60)
    print("🤖 MULTIMODAL RAG SYSTEM RESPONSE")
    print("="*60)
    print(f"\n📝 Query: {args.query}")
    print(f"🌐 Source: {args.url}")
    print(f"📊 Documents Processed: {len(documents)} ({len([d for d in documents if d['type']=='text'])} text, {len([d for d in documents if d['type']=='image'])} images)")
    
    print("\n✅ Generated Answer:")
    print("-" * 40)
    print(answer)
    
    print("\n📚 Retrieved Context Sources:")
    print("-" * 40)
    for i, ctx in enumerate(contexts, 1):
        content_preview = ctx['content'][:100] + "..." if len(ctx['content']) > 100 else ctx['content']
        print(f"{i}. [{ctx['type'].upper()}] {content_preview}")
        print(f"   Source: {ctx['source']}\n")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️  Process interrupted by user")
    except Exception as e:
        logger.error(f"Application error: {e}")
        print(f"\n❌ Error: {e}")