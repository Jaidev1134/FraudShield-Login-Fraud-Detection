# 🛡️ FraudShield – AWS Deployment Plan

## Total AWS Services: 35

---

## 1. COMPUTE (4 Services)

| # | Service | Purpose in FraudShield |
|---|---------|----------------------|
| 1 | **Amazon ECR** | Store Docker images of our Flask app |
| 2 | **Amazon ECS (Fargate)** | Run containerized Flask app serverlessly (no EC2 management) |
| 3 | **AWS Lambda** | Run scheduled tasks – DB cleanup, model retraining trigger, log processing |
| 4 | **Amazon EC2** | Bastion host for SSH access to private resources (RDS, ECS) |

---

## 2. NETWORKING & CONTENT DELIVERY (6 Services)

| # | Service | Purpose in FraudShield |
|---|---------|----------------------|
| 5 | **Amazon VPC** | Isolated network with public/private subnets for all resources |
| 6 | **Elastic Load Balancer (ALB)** | Distribute traffic across ECS containers, health checks |
| 7 | **Amazon CloudFront** | CDN for static assets (CSS, JS), caching, edge security |
| 8 | **Amazon Route 53** | DNS management, domain name routing to CloudFront/ALB |
| 9 | **NAT Gateway** | Allow private subnet resources (ECS, RDS) to access internet |
| 10 | **Amazon API Gateway** | Expose ML inference as a separate REST API endpoint |

---

## 3. STORAGE (3 Services)

| # | Service | Purpose in FraudShield |
|---|---------|----------------------|
| 11 | **Amazon S3** | Store static files, ML model artifacts, login event logs, backups |
| 12 | **Amazon EBS** | Block storage attached to EC2 bastion host |
| 13 | **Amazon S3 Glacier** | Archive old login attempt logs for long-term retention |

---

## 4. DATABASE (3 Services)

| # | Service | Purpose in FraudShield |
|---|---------|----------------------|
| 14 | **Amazon RDS (PostgreSQL)** | Replace SQLite – production relational DB for users, login_attempts, devices |
| 15 | **Amazon DynamoDB** | Store real-time session data and device fingerprints (fast key-value lookups) |
| 16 | **Amazon ElastiCache (Redis)** | Cache risk scores, rate limiting, Flask session store |

---

## 5. SECURITY & IDENTITY (8 Services)

| # | Service | Purpose in FraudShield |
|---|---------|----------------------|
| 17 | **AWS IAM** | Roles & policies for ECS tasks, Lambda, and all service permissions |
| 18 | **AWS Secrets Manager** | Store DB credentials, Flask secret key, API keys securely |
| 19 | **AWS KMS** | Encrypt RDS data, S3 objects, Secrets Manager secrets |
| 20 | **AWS WAF** | Protect ALB/CloudFront from SQL injection, XSS, bot attacks |
| 21 | **AWS Shield** | DDoS protection for CloudFront and ALB |
| 22 | **Amazon GuardDuty** | Intelligent threat detection – monitors AWS account for malicious activity |
| 23 | **AWS Certificate Manager (ACM)** | Free SSL/TLS certificates for HTTPS on ALB and CloudFront |
| 24 | **Amazon Cognito** | Optional – replace custom auth with managed user pools + MFA |

---

## 6. MONITORING & LOGGING (4 Services)

| # | Service | Purpose in FraudShield |
|---|---------|----------------------|
| 25 | **Amazon CloudWatch** | Logs from ECS/Lambda, custom metrics (risk scores), alarms, dashboards |
| 26 | **AWS CloudTrail** | Audit log of all AWS API calls for compliance |
| 27 | **AWS X-Ray** | Distributed tracing – trace request flow from ALB → ECS → RDS |
| 28 | **Amazon SNS** | Send email/SMS alerts when high-risk logins are detected |

---

## 7. CI/CD & DEVOPS (3 Services)

| # | Service | Purpose in FraudShield |
|---|---------|----------------------|
| 29 | **AWS CodePipeline** | Automated CI/CD – trigger on git push → build → deploy |
| 30 | **AWS CodeBuild** | Build Docker image, run tests, push to ECR |
| 31 | **AWS CloudFormation** | Infrastructure as Code – define all 35 services in templates |

---

## 8. ML & ANALYTICS (4 Services)

| # | Service | Purpose in FraudShield |
|---|---------|----------------------|
| 32 | **Amazon SageMaker** | Host the trained RF + IF model as a managed inference endpoint |
| 33 | **Amazon Kinesis Data Firehose** | Stream login events in real-time to S3 for analytics |
| 34 | **AWS Glue** | Crawl login event data in S3, build data catalog for querying |
| 35 | **Amazon Athena** | Run SQL queries on login event logs stored in S3 (serverless) |

---

## Architecture Flow (High-Level)

```
User → Route 53 → CloudFront (CDN + WAF + Shield)
         → ALB → ECS Fargate (Flask App)
                    → RDS PostgreSQL (users, login data)
                    → ElastiCache Redis (sessions, cache)
                    → SageMaker Endpoint (ML inference)
                    → Kinesis Firehose → S3 → Glue → Athena
                    → SNS (high-risk alerts)
                    → CloudWatch (logs + metrics)
         → S3 (static assets served via CloudFront)

CI/CD: Git Push → CodePipeline → CodeBuild → ECR → ECS Deploy

Security Layer: IAM + KMS + Secrets Manager + ACM + GuardDuty + CloudTrail
```

---

## Service Count by Category

| Category | Count |
|----------|-------|
| Compute | 4 |
| Networking & CDN | 6 |
| Storage | 3 |
| Database | 3 |
| Security & Identity | 8 |
| Monitoring & Logging | 4 |
| CI/CD & DevOps | 3 |
| ML & Analytics | 4 |
| **TOTAL** | **35** |
