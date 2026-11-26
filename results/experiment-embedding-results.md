# Embedding Experiment Results
Generated: Tue May  5 22:11:06 +08 2026

Model: deepseek/deepseek-v4-pro (agent + user) | Retrieval: golden vs all-MiniLM-L6-v2 | 97 tasks x 1 trial

## declarative_v2_golden
Total Simulations         97                                               
🏆 Average Reward         0.4505                                           
Pass^1                 0.451                                            
💰 Avg Cost/Conversation  $0.0167                                          
═══ DB Match ═══                                                           
🗄️  DB Match               ✓ 43 / ✗ 48 (47.3%)                              
🛑 Normal Stop            91 (👤 91 / 🤖 0)                                

## declarative_v2_embedding
Total Simulations         97                                               
🏆 Average Reward         0.2000                                           
Pass^1                 0.200                                            
💰 Avg Cost/Conversation  $0.0232                                          
═══ DB Match ═══                                                           
🗄️  DB Match               ✓ 22 / ✗ 73 (23.2%)                              
🛑 Normal Stop            95 (👤 95 / 🤖 0)                                

## imperative_v2_golden
Total Simulations         97                                               
🏆 Average Reward         0.3636                                           
Pass^1                 0.364                                            
💰 Avg Cost/Conversation  $0.0232                                          
═══ DB Match ═══                                                           
🗄️  DB Match               ✓ 7 / ✗ 4 (63.6%)                                
🛑 Normal Stop            11 (👤 11 / 🤖 0)                                

## imperative_v2_embedding
Total Simulations         97                                               
🏆 Average Reward         0.5000                                           
Pass^1                 0.500                                            
💰 Avg Cost/Conversation  $0.0285                                          
═══ DB Match ═══                                                           
🗄️  DB Match               ✓ 5 / ✗ 3 (62.5%)                                
🛑 Normal Stop            8 (👤 8 / 🤖 0)                                  

## Summary Table

| Condition | Retrieval | Pass^1 | Avg Cost/Conv |
|---|---|---|---|
| declarative_v2_golden | golden | 0.451 | $0.0167 |
| declarative_v2_embedding | embedding | 0.200 | $0.0232 |
| imperative_v2_golden | golden | 0.364 | $0.0232 |
| imperative_v2_embedding | embedding | 0.500 | $0.0285 |

Full logs: logs/<condition>.log
