# Portfolio Manager CLI - S3 Integration

## Overview

Your portfolio manager now supports AWS S3 integration for remote storage of your transactions.csv file. This allows you to:

- 📦 Store your transactions data in the cloud
- 🔄 Automatically sync between devices
- 💾 Backup your financial data securely
- 🌐 Access your portfolio from anywhere

## Quick Start

### 1. Install boto3

```bash
pip install boto3
```

### 2. Configure AWS Credentials

Choose one of these methods:

**Option A: AWS CLI (Recommended)**
```bash
pip install awscli
aws configure
```

**Option B: Environment Variables**
```bash
export AWS_ACCESS_KEY_ID="your_access_key"
export AWS_SECRET_ACCESS_KEY="your_secret_key"
export AWS_DEFAULT_REGION="us-east-1"
```

### 3. Enable S3 Integration

Edit `run_with_s3.sh` or set environment variables:

```bash
export S3_ENABLED=true
export S3_BUCKET_NAME="your-bucket-name"
export S3_FILE_KEY="transactions.csv"
export S3_REGION="us-east-1"
```

### 4. Test Your Setup

```bash
python3 s3_helper.py test
```

### 5. Upload Your Existing Data (First Time Only)

```bash
python3 s3_helper.py upload
```

### 6. Run the Application

```bash
./run_with_s3.sh
```

## Features

### Automatic Synchronization

When S3 is enabled:
- **On Startup**: Automatically downloads the latest transactions.csv from S3
- **On Save**: Automatically uploads changes back to S3
- **Fallback**: If S3 is unavailable, uses local file

### Manual Operations

Use the `s3_helper.py` script for manual operations:

```bash
# Show current configuration
python3 s3_helper.py config

# Test AWS connection
python3 s3_helper.py test

# Upload transactions to S3
python3 s3_helper.py upload

# Download transactions from S3
python3 s3_helper.py download

# List all files in bucket
python3 s3_helper.py list
```

## Configuration Files

### `.env.example`
Template for environment variables. Copy to `.env` and customize:
```bash
cp .env.example .env
# Edit .env with your values
```

### `run_with_s3.sh`
Quick start script with embedded configuration. Edit the configuration section:
```bash
nano run_with_s3.sh
# Update S3_BUCKET_NAME and other settings
chmod +x run_with_s3.sh
./run_with_s3.sh
```

## S3 Bucket Setup

1. **Create a Bucket** in AWS Console:
   - Go to S3 service
   - Click "Create bucket"
   - Choose a unique name
   - Select your region
   - Keep default settings (private bucket)

2. **Set Permissions**:
   - Your IAM user needs these permissions:
     - `s3:GetObject` - Read files
     - `s3:PutObject` - Write files
     - `s3:ListBucket` - List contents

3. **Upload Initial File** (optional):
   - Use the AWS console or `s3_helper.py upload`

## Security Best Practices

✅ **DO:**
- Use IAM users with minimal required permissions
- Enable S3 bucket encryption
- Use AWS credentials file (`~/.aws/credentials`)
- Enable S3 bucket versioning for backup
- Regularly rotate access keys

❌ **DON'T:**
- Commit AWS credentials to Git
- Use root account credentials
- Share credentials in plain text
- Make S3 bucket public

## Cost Information

AWS S3 pricing for a transactions.csv file:
- **Storage**: ~$0.001/month (for a few KB file)
- **Requests**: ~$0.001/month (for occasional sync)
- **Total**: Less than $0.01/month for typical usage

## Troubleshooting

### "AWS credentials not found"
```bash
# Check if credentials are configured
ls ~/.aws/credentials
cat ~/.aws/credentials

# Or check environment variables
echo $AWS_ACCESS_KEY_ID
```

### "Bucket not found"
```bash
# List your accessible buckets
python3 s3_helper.py test

# Verify bucket name
echo $S3_BUCKET_NAME
```

### "Access Denied"
- Check IAM permissions
- Verify bucket policy
- Ensure correct region

### Disable S3 to work offline
```bash
export S3_ENABLED=false
python3 f.py
```

## Files Added

- `s3_helper.py` - S3 operations helper script
- `run_with_s3.sh` - Quick start script
- `.env.example` - Configuration template
- `S3_SETUP.md` - Detailed setup guide

## Environment Variables Reference

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `S3_ENABLED` | Enable S3 integration | `false` | No |
| `S3_BUCKET_NAME` | Your S3 bucket name | `your-bucket-name` | Yes (if enabled) |
| `S3_FILE_KEY` | File name in S3 | `transactions.csv` | No |
| `S3_REGION` | AWS region | `us-east-1` | No |

## Advanced Usage

### Using Different Files

```bash
# Upload a backup file
export S3_FILE_KEY="transactions_backup.csv"
python3 s3_helper.py upload

# Download a specific file
export S3_FILE_KEY="transactions_2024.csv"
python3 s3_helper.py download
```

### Multiple Environments

Create different scripts for different environments:

```bash
# Production
export S3_BUCKET_NAME="portfolio-prod"
export S3_FILE_KEY="transactions.csv"

# Backup
export S3_BUCKET_NAME="portfolio-backup"
export S3_FILE_KEY="transactions_backup.csv"
```

## Support

For detailed information, see:
- `S3_SETUP.md` - Complete setup guide
- [AWS S3 Documentation](https://docs.aws.amazon.com/s3/)
- [Boto3 Documentation](https://boto3.amazonaws.com/v1/documentation/api/latest/index.html)

## Integration in Code

The following functions are available in `f.py`:

```python
# Download from S3
download_from_s3()
download_from_s3("custom_file.csv")

# Upload to S3
upload_to_s3()
upload_to_s3("custom_file.csv")

# Read directly from S3 (no local file)
df = read_from_s3()

# Get S3 client for custom operations
s3_client = get_s3_client()
```

## Migration Guide

### From Local to S3

1. Ensure your `transactions.csv` is up to date locally
2. Configure S3 settings
3. Test connection: `python3 s3_helper.py test`
4. Upload: `python3 s3_helper.py upload`
5. Verify: `python3 s3_helper.py list`
6. Enable S3: `export S3_ENABLED=true`
7. Run normally: `python3 f.py`

### From S3 to Local

1. Download latest: `python3 s3_helper.py download`
2. Disable S3: `export S3_ENABLED=false`
3. Run normally: `python3 f.py`

---

**Note**: This integration is optional. The portfolio manager works perfectly fine with local files if you prefer not to use S3.
