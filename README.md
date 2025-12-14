# Portfolio Manager CLI

A command-line portfolio manager for tracking stocks and investment funds with real-time prices and AWS S3 cloud backup support.

## Features

✨ **Portfolio Management**
- Track multiple stocks and funds (BIST, TEFAS, US stocks)
- Real-time price updates
- FIFO-based profit/loss calculations
- Multi-currency support (TRY, USD)
- Transaction history tracking

☁️ **Cloud Backup (AWS S3)**
- Automatic sync with AWS S3
- Download transactions on startup
- Upload changes automatically
- Works offline when S3 is disabled

📊 **Rich Display**
- Color-coded gains/losses
- Interactive views (Portfolio, Transactions, Closed positions)
- Real-time updates
- Beautiful terminal UI

## Quick Start

### Installation

**Option 1: Install with pip (Recommended)**

```bash
# From the project directory
pip install -e .

# Or install from git (when published)
pip install git+https://github.com/handybald/portfolioManagercli.git
```

**Option 2: Manual installation**

```bash
# Clone the repository
git clone https://github.com/handybald/portfolioManagercli.git
cd portfolioManagercli

# Install dependencies
pip install -r requirements.txt

# Install the package in development mode
pip install -e .
```

### First Run

```bash
# Run the portfolio manager
portfolio

# Or run the S3 helper
portfolio-s3 help
```

## Usage

### Command Line Interface

Once installed, you have two commands available:

```bash
# Main portfolio manager
portfolio

# S3 helper utility
portfolio-s3 <command>
```

### Interactive Keys

Once the program is running:

- **`p`** - Portfolio view (default)
- **`t`** - Transactions history
- **`c`** - Closed positions
- **`a`** - Add new transaction
- **`q`** - Quit

### Adding Transactions

The program stores transactions in `transactions.csv` with the following format:

```csv
Date,Ticker,Type,Shares,Price,Currency,Notes
2025-12-08,MCHP,BUY,18.0,63.55,USD,
2025-12-08,NXPI,BUY,6.0,228.5,USD,
```

## S3 Cloud Backup Setup

### Prerequisites

1. AWS Account
2. S3 Bucket
3. AWS Credentials configured

### Configuration

Edit `.env` file:

```bash
# Enable S3
S3_ENABLED=true

# Your bucket details
S3_BUCKET_NAME=your-bucket-name
S3_FILE_KEY=transactions.csv
S3_REGION=us-east-1
```

### AWS Credentials

Configure using one of these methods:

```bash
# Method 1: AWS CLI
aws configure

# Method 2: Environment variables
export AWS_ACCESS_KEY_ID="your_key"
export AWS_SECRET_ACCESS_KEY="your_secret"

# Method 3: Credentials file
# Create ~/.aws/credentials with your credentials
```

### S3 Management Tools

```bash
# Test connection
portfolio-s3 test

# Upload transactions to S3
portfolio-s3 upload

# Download from S3
portfolio-s3 download

# List bucket contents
portfolio-s3 list

# Show configuration
portfolio-s3 config

# Show help
portfolio-s3 help
```

## File Structure

```
portfolioManagercli/
├── portfolio_manager/      # Main package
│   ├── __init__.py        # Package initialization
│   ├── __main__.py        # Main program
│   └── s3_helper.py       # S3 management utility
│
├── docs/                  # Documentation
│   ├── README_S3.md       # S3 user guide
│   ├── S3_SETUP.md        # Detailed S3 setup
│   ├── S3_QUICKREF.md     # S3 quick reference
│   ├── S3_CHANGES.md      # Technical changes
│   └── IAM_POLICY.md      # AWS IAM policy guide
│
├── setup.py               # Package setup
├── requirements.txt       # Dependencies
├── README.md              # This file
├── LICENSE                # MIT License
├── .env.example           # Configuration template
├── .gitignore            # Git ignore rules
├── transactions.csv       # Your transaction data
└── price_cache.pkl        # Cached prices
```

## Supported Tickers

- **Turkish Stocks**: BIST tickers (e.g., BMSTL.IS, AKFYE.IS)
- **Turkish Funds**: TEFAS funds (e.g., YLB-TEFAS, YZG-TEFAS)
- **US Stocks**: Any ticker on major US exchanges (e.g., MCHP, NXPI)
- **Gold**: ALTIN (Turkish gold price)

## Documentation

| File | Description |
|------|-------------|
| `README.md` | This file - main documentation |
| `docs/S3_QUICKREF.md` | Quick reference for S3 features |
| `docs/README_S3.md` | Complete S3 user guide |
| `docs/S3_SETUP.md` | Detailed S3 setup instructions |
| `docs/IAM_POLICY.md` | AWS IAM policy configuration |
| `docs/S3_CHANGES.md` | Technical implementation details |

## Examples

### Example 1: Basic Usage (Local Only)

```bash
# Disable S3 in .env
S3_ENABLED=false

# Run
portfolio
```

### Example 2: With S3 Sync

```bash
# Enable S3 in .env
S3_ENABLED=true
S3_BUCKET_NAME=my-portfolio-data

# Test connection
portfolio-s3 test

# Run (auto-syncs with S3)
portfolio
```

### Example 3: Multi-Device Sync

```bash
# On Computer A
portfolio-s3 upload    # Upload your data

# On Computer B
portfolio-s3 download  # Download the data
portfolio              # Work with it
# Changes are auto-uploaded on save
```

## Troubleshooting

### S3 Connection Issues

```bash
# Check configuration
portfolio-s3 config

# Test connection
portfolio-s3 test

# Check AWS credentials
aws sts get-caller-identity
```

### Missing Dependencies

```bash
# Reinstall the package
pip install --force-reinstall -e .
```

### Program Won't Start

```bash
# Check if installed
pip show portfolio-manager-cli

# Reinstall
pip uninstall portfolio-manager-cli
pip install -e .
```

## Requirements

- Python 3.7+
- Internet connection (for price updates)
- AWS Account (optional, for S3 backup)

## Dependencies

```
yfinance        # Stock price data
pandas          # Data manipulation
rich            # Terminal UI
tefas           # Turkish fund data
tvDatafeed      # TradingView data
boto3           # AWS S3 (optional)
python-dotenv   # Configuration
```

## Security Notes

- Never commit `.env` file with credentials
- Use IAM users with minimal permissions
- Enable S3 bucket encryption
- Regularly rotate AWS access keys
- Keep your transaction data private

## Cost Information

**S3 Costs** (for typical usage):
- Storage: < $0.001/month
- Requests: < $0.001/month  
- **Total: < $0.01/month**

## Tips

1. **Backup**: Keep local backups of `transactions.csv`
2. **Testing**: Test S3 with a test bucket first
3. **Offline**: Works perfectly without S3 enabled
4. **Updates**: Pull latest changes and run `pip install --upgrade -e .`
5. **Uninstall**: Run `pip uninstall portfolio-manager-cli`

## License

This project is provided as-is for personal use.

## Support

For issues or questions:
1. Check the documentation in `docs/` directory
2. Review AWS IAM policy (`docs/IAM_POLICY.md`)
3. Test S3 connection (`portfolio-s3 test`)

---

**Made with ❤️ for portfolio tracking**
