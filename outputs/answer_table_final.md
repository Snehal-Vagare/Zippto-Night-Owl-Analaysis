| Q | Answer | Python | SQL |
|---|---|---|---|
| Q1 | 316,981 delivered orders after cleaning | 03_clean.py | sql/answers.sql @Q1 |
| Q2 | 1. Bengaluru Rs 32,123,772; 2. Mumbai Rs 29,164,027; 3. Gurugram Rs 17,017,373; 4. Hyderabad Rs 16,815,853 | 05_answers.py | sql/answers.sql @Q2 |
| Q3 | 16.89% of orders since launch are night orders (29,343 of 173,726) | 05_answers.py | sql/answers.sql @Q3 |
| Q4 | night AOV Rs 475.08; day AOV Rs 575.30 | 05_answers.py | sql/answers.sql @Q4 |
| Q5 | on-time night 80.31%; day 66.58% | 05_answers.py | sql/answers.sql @Q5 |
| Q6 | margin per order: night Rs -21.52; day Rs 97.17 | 05_answers.py | sql/answers.sql @Q6 |
| Q7 | Hyderabad (Rs -52.14 per night order) | 05_answers.py | sql/answers.sql @Q7 |
| Q8 | 85.72% of 8,968 night customers placed 2+ night orders (alternative reading, 2+ orders of any hour: 97.97%) | 05_answers.py | sql/answers.sql @Q8 |
| Q9 | refund rate night 2.72%; day 1.81% | 05_answers.py | sql/answers.sql @Q9 |
| Q10 | 3,685 duplicate rows removed from real orders (raw file has 3,702 repeated order_ids; 17 were copies of test orders) | 03_clean.py | sql/answers.sql @Q10 |
| Q11 | 102,224 raw rows have UTC timestamps | 03_clean.py | sql/answers.sql @Q11 |
| Q12 | free delivery 0.7467, control 0.6501 night orders per assigned user; lift 14.85% (95% CI 9.99% to 19.72%, p < 0.0001) | 06_experiment.py | sql/answers.sql @Q12 |
