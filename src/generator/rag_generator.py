import os
from openai import OpenAI
from typing import List, Dict
from src.utils.logger import get_logger

logger = get_logger(__name__)

class RAGGenerator:
    def __init__(self, model: str = "gpt-4o"):
        self.model = model
        self.client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

    def generate(self, query: str, retrieved_contexts: List[Dict]) -> str:
        """Generate response using retrieved multimodal contexts"""
        if not retrieved_contexts:
            return "I couldn't find any relevant information to answer your question."
        
        # Separate text and image contexts for better formatting
        text_contexts = [ctx for ctx in retrieved_contexts if ctx['type'] == 'text']
        image_contexts = [ctx for ctx in retrieved_contexts if ctx['type'] == 'image']
        
        # Build context string with clear separation
        context_parts = []
        
        if text_contexts:
            context_parts.append("TEXT INFORMATION:")
            for i, ctx in enumerate(text_contexts, 1):
                source_info = f"Source: {ctx['source']}"
                context_parts.append(f"{i}. {ctx['content']}\n   ({source_info})")
        
        if image_contexts:
            context_parts.append("\nIMAGE DESCRIPTIONS:")
            for i, ctx in enumerate(image_contexts, 1):
                source_info = f"Image source: {ctx['source']}"
                context_parts.append(f"{i}. {ctx['content']}\n   ({source_info})")
        
        context_str = "\n\n".join(context_parts)
        
        # Enhanced system prompt for multimodal understanding
        system_prompt = """You are an expert assistant that analyzes and synthesizes information from multiple sources including text content and image descriptions. 
        
Your task:
1. Answer the user's question using ONLY the provided context
2. Integrate information from both text and image sources when relevant
3. Cite specific sources in your response
4. If the context contains contradictory information, acknowledge it
5. Be precise and factual, avoiding speculation beyond the provided context
6. If the context is insufficient, clearly state what information is missing

Format your response clearly and cite sources using the format [Source: ...]"""

        messages = [
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": f"Context Information:\n{context_str}\n\nUser Question: {query}\n\nPlease provide a comprehensive answer based on the available context."
            }
        ]

        try:
            logger.debug(f"Generating response for query: {query}")
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=1000,
                temperature=0.3
            )
            
            generated_response = response.choices[0].message.content
            logger.debug("Response generated successfully")
            return generated_response
            
        except Exception as e:
            logger.error(f"Error generating response: {e}")
            return f"I encountered an error while generating the response: {str(e)}"
    
    def generate_summary(self, contexts: List[Dict]) -> str:
        """Generate a summary of all retrieved contexts"""
        if not contexts:
            return "No content available for summary."
        
        context_str = "\n\n".join([
            f"[{ctx['type'].upper()}]: {ctx['content'][:200]}..."
            for ctx in contexts
        ])
        
        messages = [
            {
                "role": "system",
                "content": "Provide a concise summary of the following multimodal content."
            },
            {
                "role": "user",
                "content": f"Content to summarize:\n{context_str}"
            }
        ]
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=300,
                temperature=0.3
            )
    
        except Exception as e:
            logger.error(f"Error generating summary: {e}")
            return "Unable to generate summary."