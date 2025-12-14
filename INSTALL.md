# Quick Installation Guide

## Install with pip

```bash
# Navigate to the project directory
cd portfolioManagercli

# Install the package
pip install -e .
```

## Usage

After installation, two commands are available globally:

```bash
# Main portfolio manager
portfolio

# S3 helper utility  
portfolio-s3 <command>
```

## Configuration

1. Copy the example environment file:
```bash
cp .env.example .env
```

2. Edit `.env` with your settings:
```bash
nano .env
```

3. Configure S3 (optional):
```
S3_ENABLED=true
S3_BUCKET_NAME=your-bucket-name
S3_FILE_KEY=transactions.csv
S3_REGION=us-east-1
```

## S3 Commands

```bash
portfolio-s3 test       # Test S3 connection
portfolio-s3 upload     # Upload transactions
portfolio-s3 download   # Download transactions
portfolio-s3 list       # List bucket files
portfolio-s3 config     # Show configuration
portfolio-s3 help       # Show help
```

## Uninstall

```bash
pip uninstall portfolio-manager-cli
```

## Update

```bash
# Pull latest changes
git pull

# Reinstall
pip install --upgrade -e .
```

## Development Mode

The `-e` flag installs in "editable" mode, meaning changes to the source code are immediately reflected without reinstalling.

## Package Structure

```
portfolioManagercli/
├── portfolio_manager/      # Main package
│   ├── __init__.py        # Package info
│   ├── __main__.py        # Main program
│   └── s3_helper.py       # S3 utility
├── docs/                  # Documentation
├── setup.py               # Package setup
├── requirements.txt       # Dependencies
├── .env.example           # Config template
└── README.md              # Documentation
```

## First Run

```bash
# Test S3 connection (if enabled)
portfolio-s3 test

# Run the portfolio manager
portfolio
```

## Documentation

See `docs/` directory for detailed guides:
- `README_S3.md` - S3 user guide
- `S3_SETUP.md` - S3 setup instructions
- `S3_QUICKREF.md` - Quick reference
- `IAM_POLICY.md` - AWS permissions

Enjoy! 🚀
