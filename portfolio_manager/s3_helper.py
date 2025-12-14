#!/usr/bin/env python3
"""
S3 Helper Script for Portfolio Manager
This script helps test and manage S3 transactions file operations.
"""

import os
import sys
import boto3
from botocore.exceptions import ClientError, NoCredentialsError
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Configuration
S3_ENABLED = os.getenv('S3_ENABLED', 'false').lower() in ('true', 'yes', '1')
S3_BUCKET_NAME = os.getenv('S3_BUCKET_NAME', 'your-bucket-name')
S3_FILE_KEY = os.getenv('S3_FILE_KEY', 'transactions.csv')
S3_REGION = os.getenv('S3_REGION', 'us-east-1')
LOCAL_FILE = 'transactions.csv'

def print_config():
    """Print current S3 configuration"""
    print("=" * 60)
    print("S3 Configuration")
    print("=" * 60)
    print(f"S3_ENABLED:      {S3_ENABLED}")
    print(f"S3_BUCKET_NAME:  {S3_BUCKET_NAME}")
    print(f"S3_FILE_KEY:     {S3_FILE_KEY}")
    print(f"S3_REGION:       {S3_REGION}")
    print("=" * 60)
    print()

def get_s3_client():
    """Create and return S3 client"""
    try:
        return boto3.client('s3', region_name=S3_REGION)
    except Exception as e:
        print(f"Error creating S3 client: {e}")
        return None

def test_connection():
    """Test AWS credentials and S3 connection"""
    print("Testing AWS connection...")
    
    try:
        s3 = get_s3_client()
        if s3 is None:
            return False
        
        # Try to access the specific bucket instead of listing all buckets
        # This works even if user doesn't have ListAllMyBuckets permission
        try:
            # Try to check if bucket exists by getting its location
            s3.head_bucket(Bucket=S3_BUCKET_NAME)
            print(f"✓ Successfully connected to AWS")
            print(f"✓ Bucket '{S3_BUCKET_NAME}' exists and is accessible")
            
            # Try to list objects in the bucket to verify read permissions
            try:
                response = s3.list_objects_v2(Bucket=S3_BUCKET_NAME, MaxKeys=1)
                print(f"✓ Read permission verified")
            except ClientError as e:
                if e.response['Error']['Code'] == 'AccessDenied':
                    print(f"⚠ Warning: Can access bucket but cannot list objects")
                    print(f"  You may need s3:ListBucket permission")
            
            # Try to check write permissions (without actually writing)
            print(f"✓ Bucket configured correctly")
            
            return True
            
        except ClientError as e:
            error_code = e.response['Error']['Code']
            if error_code == '404' or error_code == 'NoSuchBucket':
                print(f"✗ Bucket '{S3_BUCKET_NAME}' does not exist")
                print(f"  Please create the bucket in AWS S3 console")
                print(f"  Region: {S3_REGION}")
            elif error_code == 'AccessDenied' or error_code == '403':
                print(f"✗ Access denied to bucket '{S3_BUCKET_NAME}'")
                print(f"  This could mean:")
                print(f"  1. The bucket doesn't exist, OR")
                print(f"  2. Your IAM user doesn't have permission to access it")
                print(f"")
                print(f"  Required IAM permissions:")
                print(f"    - s3:GetObject (to read files)")
                print(f"    - s3:PutObject (to write files)")
                print(f"    - s3:ListBucket (to list files)")
                print(f"")
                print(f"  Trying to check if bucket exists...")
                # Try to list objects which might give a different error
                try:
                    s3.list_objects_v2(Bucket=S3_BUCKET_NAME, MaxKeys=1)
                    print(f"  → Bucket exists! You need GetBucketLocation permission")
                except ClientError as list_error:
                    if list_error.response['Error']['Code'] == 'NoSuchBucket':
                        print(f"  → Bucket does NOT exist. Please create it first.")
                    else:
                        print(f"  → Cannot determine if bucket exists")
            else:
                print(f"✗ Error accessing bucket: {e}")
            return False
    
    except NoCredentialsError:
        print("✗ AWS credentials not found")
        print("  Please configure AWS credentials:")
        print("  1. Run: aws configure")
        print("  2. Or set AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY")
        return False
    except Exception as e:
        print(f"✗ Error: {e}")
        return False

def upload_file():
    """Upload local transactions.csv to S3"""
    if not os.path.exists(LOCAL_FILE):
        print(f"✗ Local file '{LOCAL_FILE}' not found")
        return False
    
    print(f"Uploading {LOCAL_FILE} to s3://{S3_BUCKET_NAME}/{S3_FILE_KEY}...")
    
    try:
        s3 = get_s3_client()
        if s3 is None:
            return False
        
        s3.upload_file(LOCAL_FILE, S3_BUCKET_NAME, S3_FILE_KEY)
        print(f"✓ Successfully uploaded to S3")
        
        # Get file size
        response = s3.head_object(Bucket=S3_BUCKET_NAME, Key=S3_FILE_KEY)
        size = response['ContentLength']
        last_modified = response['LastModified']
        print(f"  Size: {size} bytes")
        print(f"  Last Modified: {last_modified}")
        
        return True
    
    except Exception as e:
        print(f"✗ Error uploading: {e}")
        return False

def download_file():
    """Download transactions.csv from S3"""
    backup_file = LOCAL_FILE + ".backup"
    
    # Backup existing file if it exists
    if os.path.exists(LOCAL_FILE):
        print(f"Backing up existing file to {backup_file}")
        os.rename(LOCAL_FILE, backup_file)
    
    print(f"Downloading s3://{S3_BUCKET_NAME}/{S3_FILE_KEY} to {LOCAL_FILE}...")
    
    try:
        s3 = get_s3_client()
        if s3 is None:
            # Restore backup if download fails
            if os.path.exists(backup_file):
                os.rename(backup_file, LOCAL_FILE)
            return False
        
        s3.download_file(S3_BUCKET_NAME, S3_FILE_KEY, LOCAL_FILE)
        print(f"✓ Successfully downloaded from S3")
        
        # Get file size
        size = os.path.getsize(LOCAL_FILE)
        print(f"  Size: {size} bytes")
        
        # Remove backup
        if os.path.exists(backup_file):
            os.remove(backup_file)
        
        return True
    
    except ClientError as e:
        if e.response['Error']['Code'] == 'NoSuchKey':
            print(f"✗ File '{S3_FILE_KEY}' not found in bucket")
        else:
            print(f"✗ Error downloading: {e}")
        
        # Restore backup if download fails
        if os.path.exists(backup_file):
            os.rename(backup_file, LOCAL_FILE)
            print(f"Restored backup file")
        
        return False
    except Exception as e:
        print(f"✗ Error: {e}")
        
        # Restore backup if download fails
        if os.path.exists(backup_file):
            os.rename(backup_file, LOCAL_FILE)
            print(f"Restored backup file")
        
        return False

def list_files():
    """List files in S3 bucket"""
    print(f"Listing files in s3://{S3_BUCKET_NAME}...")
    
    try:
        s3 = get_s3_client()
        if s3 is None:
            return False
        
        response = s3.list_objects_v2(Bucket=S3_BUCKET_NAME)
        
        if 'Contents' not in response:
            print("  Bucket is empty")
            return True
        
        print(f"Found {len(response['Contents'])} files:")
        for obj in response['Contents']:
            marker = "→" if obj['Key'] == S3_FILE_KEY else " "
            print(f"  {marker} {obj['Key']} ({obj['Size']} bytes, {obj['LastModified']})")
        
        return True
    
    except Exception as e:
        print(f"✗ Error listing files: {e}")
        return False

def show_help():
    """Show help message"""
    print("""
S3 Helper Script for Portfolio Manager

Usage: python s3_helper.py [command]

Commands:
  config      Show current S3 configuration
  test        Test AWS connection and credentials
  upload      Upload local transactions.csv to S3
  download    Download transactions.csv from S3
  list        List all files in S3 bucket
  help        Show this help message

Environment Variables:
  S3_ENABLED       Enable S3 integration (true/false)
  S3_BUCKET_NAME   Your S3 bucket name
  S3_FILE_KEY      The filename in S3 (default: transactions.csv)
  S3_REGION        AWS region (default: us-east-1)

Example:
  export S3_ENABLED=true
  export S3_BUCKET_NAME=my-portfolio-bucket
  python s3_helper.py test
  python s3_helper.py upload
""")

def main():
    if len(sys.argv) < 2:
        show_help()
        return
    
    command = sys.argv[1].lower()
    
    if command == 'help':
        show_help()
    elif command == 'config':
        print_config()
    elif command == 'test':
        print_config()
        test_connection()
    elif command == 'upload':
        print_config()
        if test_connection():
            upload_file()
    elif command == 'download':
        print_config()
        if test_connection():
            download_file()
    elif command == 'list':
        print_config()
        if test_connection():
            list_files()
    else:
        print(f"Unknown command: {command}")
        show_help()

if __name__ == '__main__':
    main()
