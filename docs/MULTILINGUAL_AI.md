# Multilingual discovery

The search endpoint accepts English, Hindi and Marathi text, including mixed scripts. Local dictionary hints augment the original query for hybrid retrieval. The response includes the original query, detected scripts, candidates and retrieval text. Devanagari alone cannot reliably distinguish Hindi from Marathi. Other scripts fall back to unchanged text.

The frontend language selector persists its setting locally. Public navigation and search entry labels are localized. Other interface text remains in English. Registry text remains unchanged.

## Model candidates

[BGE-M3](https://huggingface.co/BAAI/bge-m3) offers 1024-dimensional dense vectors and supports multilingual retrieval. [Multilingual E5 large](https://huggingface.co/intfloat/multilingual-e5-large) is another candidate with query and passage prefixes. Both cards identify MIT licensing. Neither has been validated for clinical use here. Benchmark retrieval, latency, memory and hardware on the deployment environment before selection. Pin the model revision and rebuild the vector index when changing models. The existing embedding abstraction remains in use.

No external translation service is called by the query normalizer. Voice input and clinical translation are not enabled.
