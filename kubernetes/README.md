# Kubernetes Deployment

This directory contains Kubernetes manifests for deploying the trading system in a cloud-native manner.

## Prerequisites

- Kubernetes cluster (1.24+)
- kubectl configured
- Persistent volume provisioner
- Optional: Helm for simplified deployment

## Quick Start

```bash
# 1. Create namespace
kubectl create namespace trading-system

# 2. Create secrets
kubectl create secret generic trading-secrets \
  --from-literal=DB_PASSWORD=your_db_password \
  --from-literal=REDIS_PASSWORD=your_redis_password \
  --from-literal=BROKER_API_KEY=your_broker_key \
  --from-literal=BROKER_API_SECRET=your_broker_secret \
  --namespace=trading-system

# 3. Apply ConfigMaps
kubectl apply -f config/ --namespace=trading-system

# 4. Deploy services
kubectl apply -f deployments/ --namespace=trading-system
kubectl apply -f services/ --namespace=trading-system

# 5. Verify deployment
kubectl get pods --namespace=trading-system
kubectl get services --namespace=trading-system
```

## Architecture

```
┌─────────────────────────────────────────────────┐
│                  Ingress                        │
│          (Load Balancer / Nginx)                │
└─────────────────────────────────────────────────┘
                     │
      ┌──────────────┼──────────────┐
      │              │              │
┌─────▼─────┐  ┌────▼─────┐  ┌────▼─────┐
│    API    │  │Dashboard │  │ Grafana  │
│  Service  │  │ Service  │  │ Service  │
└─────┬─────┘  └────┬─────┘  └────┬─────┘
      │            │              │
      └────────────┼──────────────┘
                   │
      ┌────────────┼────────────┐
      │            │            │
┌─────▼─────┐ ┌───▼────┐  ┌───▼────┐
│PostgreSQL │ │ Redis  │  │Worker  │
│ StatefulSet│ │Deployment│ Deployment│
└───────────┘ └────────┘  └────────┘
```

## Components

### StatefulSets
- PostgreSQL with TimescaleDB
- Persistent storage for database

### Deployments
- API (FastAPI)
- Worker (Prefect)
- Dashboard (Streamlit)
- Redis
- MLflow
- Prometheus
- Grafana

### Services
- api-service (ClusterIP)
- dashboard-service (LoadBalancer/NodePort)
- postgres-service (ClusterIP)
- redis-service (ClusterIP)
- grafana-service (LoadBalancer/NodePort)

### ConfigMaps
- Database configuration
- Strategy parameters
- Risk limits

### Secrets
- Database credentials
- Broker API keys
- External service tokens

## Scaling

```bash
# Scale API pods
kubectl scale deployment api --replicas=3 --namespace=trading-system

# Scale Worker pods
kubectl scale deployment worker --replicas=2 --namespace=trading-system

# View HPA (Horizontal Pod Autoscaler) if configured
kubectl get hpa --namespace=trading-system
```

## Monitoring

```bash
# View logs
kubectl logs -f deployment/api --namespace=trading-system
kubectl logs -f deployment/worker --namespace=trading-system

# Port forward to access services locally
kubectl port-forward svc/api-service 8000:8000 --namespace=trading-system
kubectl port-forward svc/dashboard-service 8501:8501 --namespace=trading-system
kubectl port-forward svc/grafana-service 3000:3000 --namespace=trading-system
```

## Backup & Recovery

```bash
# Backup PostgreSQL
kubectl exec -it postgres-0 --namespace=trading-system -- \
  pg_dump -U trader trading_system > backup.sql

# Restore PostgreSQL
kubectl exec -i postgres-0 --namespace=trading-system -- \
  psql -U trader trading_system < backup.sql
```

## Cost Optimization

### AWS EKS
- Use Spot Instances for worker pods
- t3.medium for API/Dashboard (₹2-3k/month)
- r5.large for database (₹4-5k/month)
- Total: ₹8-12k/month

### GCP GKE
- Use Preemptible VMs for workers
- e2-medium for API/Dashboard
- n1-standard-2 for database
- Total: Similar to AWS

### DigitalOcean Kubernetes
- Basic Droplet nodes
- 2 nodes x 4GB = ₹3-4k/month
- Block storage extra

## Production Checklist

- [ ] Resource limits defined for all pods
- [ ] Liveness and readiness probes configured
- [ ] Secrets properly encrypted
- [ ] Persistent volumes configured with backups
- [ ] Monitoring and alerts set up
- [ ] Ingress controller configured
- [ ] TLS certificates installed
- [ ] Network policies defined
- [ ] Pod security policies enforced
- [ ] Regular backup schedule
