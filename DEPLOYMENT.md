# Deployment Guide

## Local Deployment

1. Build Docker image:
   docker build -t aileadbooking:latest .
2. Run container:
   docker run -d -p 8000:8000 aileadbooking:latest

## Cloud Deployment

- Deploy to any cloud supporting Docker (Azure, AWS, GCP).
- Use environment variables for secrets.
- Set up persistent storage for leads.db.

## CI/CD

- GitHub Actions workflow in .github/workflows/ci-cd.yml automates tests and Docker build.

## Production Checklist

- Set secure environment variables
- Configure HTTPS
- Monitor logs (audit.log)
- Scale with multiple containers if needed

## Contact

For support, open an issue or contact the maintainer.
