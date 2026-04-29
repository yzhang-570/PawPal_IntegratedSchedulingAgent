# Model Card

## AI Collaboration
Initially, my project had a bug where a reference to the same instance of a task would be scheduled across different days, resulting in scheduling conflicts. AI enabled me to quickly scan and debugging my codebase for this small error that was causing larger problems.

One flawed suggestion the AI gave me was to store tasks in the session state, which was redundant since tasks are stored directly in the pet, which is stored separately in session state already.

I also used AI to quickly generate an initial system architecture diagram that accurately reflected data flows in my project, which I could then refine.

## Biases and Limitations
Due to priority classification being hardcoded, vet, surgery, and medicine always map to high priority, and brush, play, and groom always map to low. This creates false positives and false negatives.

The model I chose to use (flan-t5-small) also struggles with domain-specific nuance and edge cases due to not being fine-tuned on pet care vocabulary.

Given the opportunity, I would try to implement fine tuning or a more sophisticated model to handle these nuances.


