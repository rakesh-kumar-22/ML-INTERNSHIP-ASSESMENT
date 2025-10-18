import faiss
import numpy as np
import pickle
from typing import List, Dict, Tuple
from src.embedder.multimodal_embedder import MultimodalEmbedder
from src.utils.helpers import chunk_text
from src.utils.logger import get_logger
import os

logger = get_logger(__name__)

class MultimodalVectorStore:
    def __init__(self, embedder: MultimodalEmbedder):
        self.embedder = embedder
        self.index = None
        self.metadata = []  # List of dicts: {"type": "text"|"image", "content": str, "source": str}
        self.document_count = {"text": 0, "image": 0}

    def add_documents(self, docs: List[Dict]):
        """Add multimodal documents to the vector store"""
        texts_to_embed = []
        new_metadata = []
        
        logger.info(f"Processing {len(docs)} documents...")
        
        for doc in docs:
            if doc["type"] == "image":
                try:
                    # Generate detailed description for image
                    desc = self.embedder.describe_image(doc["content"])
                    texts_to_embed.append(desc)
                    new_metadata.append({
                        "type": "image", 
                        "content": desc, 
                        "source": doc["source"],
                        "original_path": doc["content"]
                    })
                    self.document_count["image"] += 1
                    logger.debug(f"Processed image: {doc['source']}")
                except Exception as e:
                    logger.warning(f"Failed to process image {doc['source']}: {e}")
                    continue
                    
            elif doc["type"] == "text":
                # Handle text content - chunk if necessary
                if len(doc["content"]) > 1000:  # Chunk large text
                    chunks = chunk_text(doc["content"], chunk_size=500, overlap=50)
                    for i, chunk in enumerate(chunks):
                        texts_to_embed.append(chunk)
                        new_metadata.append({
                            "type": "text", 
                            "content": chunk, 
                            "source": f"{doc['source']}#chunk-{i+1}"
                        })
                else:
                    texts_to_embed.append(doc["content"])
                    new_metadata.append({
                        "type": "text", 
                        "content": doc["content"], 
                        "source": doc["source"]
                    })
                self.document_count["text"] += 1

        if not texts_to_embed:
            logger.warning("No valid content to embed")
            return

        # Generate embeddings
        logger.info(f"Generating embeddings for {len(texts_to_embed)} items...")
        embeddings = self.embedder.embed_text(texts_to_embed)
        
        # Initialize or update FAISS index
        dim = len(embeddings[0])
        if self.index is None:
            self.index = faiss.IndexFlatL2(dim)
            logger.info(f"Created new FAISS index with dimension {dim}")
        
        # Add to index
        self.index.add(np.array(embeddings).astype('float32'))
        self.metadata.extend(new_metadata)
        
        logger.info(f"Added {len(embeddings)} embeddings to vector store")
        logger.info(f"Total documents: {self.document_count['text']} text, {self.document_count['image']} images")

    def search(self, query: str, k: int = 5) -> List[Dict]:
        """Search for relevant documents using semantic similarity"""
        if self.index is None or len(self.metadata) == 0:
            logger.warning("No documents in vector store")
            return []
        
        # Ensure k doesn't exceed available documents
        k = min(k, len(self.metadata))
        
        logger.debug(f"Searching for query: '{query}' (k={k})")
        
        # Generate query embedding
        query_emb = self.embedder.embed_text([query])[0]
        query_emb = np.array([query_emb]).astype('float32')
        
        # Search in FAISS index
        distances, indices = self.index.search(query_emb, k)
        
        # Collect results with similarity scores
        results = []
        for i, idx in enumerate(indices[0]):
            if idx < len(self.metadata):
                result = self.metadata[idx].copy()
                result['similarity_score'] = float(distances[0][i])
                results.append(result)
        
        logger.debug(f"Found {len(results)} relevant documents")
        return results
    
    def get_stats(self) -> Dict:
        """Get statistics about the vector store"""
        return {
            "total_documents": len(self.metadata),
            "text_documents": self.document_count["text"],
            "image_documents": self.document_count["image"],
            "index_size": self.index.ntotal if self.index else 0
        }