# GCP Identity Platform MCP Server

## Project Intentions

**Goal**: Create a production-ready Model Context Protocol (MCP) server that integrates with GCP Identity Platform for OAuth authentication, allowing Claude.ai to securely connect to APIs.

**Philosophy**: 
- **KISS** (Keep It Simple Stupid) - Avoid unnecessary complexity
- **YAGNI** (You Aren't Gonna Need It) - Don't build features until needed
- **100% Infrastructure as Code** - Everything deployed via Terraform
- **Use Managed Services** - Leverage GCP Identity Platform instead of custom OAuth
- **Zero Security Leakage** - No secrets or personal data in repository

## Architecture Vision

```
Claude.ai → OAuth Flow → GCP Identity Platform → JWT Token → MCP Server → Your APIs
```

**Components**:
- **GCP Identity Platform**: Handles OAuth authorization server responsibilities
- **FastAPI MCP Server**: Acts as OAuth resource server (token verification + MCP endpoints)
- **Cloud Run**: Auto-scaling serverless deployment
- **Secret Manager**: Secure runtime secret storage

## Current Progress

### ✅ Completed

**Core Infrastructure**:
- [x] FastAPI MCP server with token verification (`main.py`)
- [x] Terraform configuration for GCP resources (`main.tf`)
- [x] Docker containerization with health checks
- [x] Cloud Build configuration for CI/CD
- [x] Automated deployment script

**Security & Production Readiness**:
- [x] **Zero secrets in repository** - All sensitive data via `.env` (gitignored)
- [x] Environment variable validation with fail-fast behavior
- [x] Structured logging with searchable prefixes
- [x] Health check endpoint for Cloud Run monitoring
- [x] Service account with minimal required permissions
- [x] Secret Manager integration for runtime secrets

**OAuth Integration**:
- [x] OAuth server metadata endpoint (`/.well-known/oauth-authorization-server`)
- [x] Protected resource metadata endpoint (`/.well-known/oauth-protected-resource`)
- [x] JWT token verification against GCP Identity Platform
- [x] PKCE and Dynamic Client Registration support

**Development Experience**:
- [x] Comprehensive test suite (8 tests covering all endpoints)
- [x] Local development setup with pytest
- [x] Clear error messages and troubleshooting guide
- [x] Git workflow with feature branches

### 🚧 In Progress

**Deployment Setup**:
- [ ] Create `.env` file with actual project values
- [ ] Test initial deployment to GCP
- [ ] Verify OAuth endpoints work with Claude.ai

### 📋 Next Steps (When Needed)

**Optional Enhancements** (YAGNI - only if required):
- [ ] Google OAuth provider for enterprise SSO
- [ ] Custom domain setup
- [ ] Additional MCP tools beyond `get_user_info`
- [ ] Monitoring and alerting
- [ ] Rate limiting
- [ ] Request/response caching

## File Structure

```
├── main.py                 # KISS FastAPI MCP server (142 lines)
├── main.tf                 # Terraform IaC configuration 
├── requirements.txt        # Python dependencies (minimal)
├── Dockerfile             # Container definition with health checks
├── cloudbuild.yaml        # GCP build configuration
├── deploy.sh              # One-click deployment script
├── terraform.tfvars       # Public config (NO secrets)
├── .env.example           # Template for local secrets
├── test_main.py           # Test suite
└── README.md              # User documentation
```

## Security Model

**✅ Safe to make repository public**:
- No project IDs, billing accounts, or OAuth secrets in any committed files
- All personal data lives in `.env` file (gitignored)
- Terraform state stored locally (also gitignored)
- Deploy script validates environment before proceeding

**Secret handling**:
1. **Local secrets** → `.env` file (development)
2. **Runtime secrets** → GCP Secret Manager (production)
3. **Infrastructure secrets** → Terraform variables from environment

## Development Workflow

```bash
# 1. Setup
cp .env.example .env
vim .env  # Add your GCP project ID and optional configs

# 2. Test locally
python -m pytest test_main.py -v

# 3. Deploy
./deploy.sh

# 4. Verify
curl $(terraform output -raw mcp_server_url)/health
```

## Success Criteria

- [x] **Simplicity**: Core server under 150 lines of Python
- [x] **Security**: Zero secrets in repository, safe to open source
- [x] **Reliability**: Production-ready error handling and logging  
- [x] **Maintainability**: Clear code, comprehensive tests, good documentation
- [ ] **Functionality**: Successfully authenticates Claude.ai users (pending test)

## Technology Choices

**Language**: Python 3.11+ (simple, well-supported)
**Framework**: FastAPI (modern, async, auto-documentation)
**Cloud**: GCP (Identity Platform, Cloud Run, Secret Manager)  
**IaC**: Terraform (declarative, version-controlled)
**Auth**: GCP Identity Platform (managed OAuth server)
**Testing**: pytest (simple, effective)

## Non-Goals

- Custom OAuth server implementation
- Complex microservices architecture  
- Advanced features before basic functionality works
- Support for multiple cloud providers
- Custom identity providers beyond Google OAuth