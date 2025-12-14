# IAM Policy for Portfolio Manager S3 Access

## Current Situation

**IAM User**: `IAMUSER`  
**Bucket**: `BUCKETNAME`  
**Region**: `REGION`

## Required Permissions

Your IAM user needs the following permissions to work with the portfolio manager:

### Minimal Policy (Recommended)

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "PortfolioManagerS3Access",
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:PutObject",
        "s3:ListBucket"
      ],
      "Resource": [
        "arn:aws:s3:::BUCKETNAME",
        "arn:aws:s3:::BUCKETNAME/*"
      ]
    }
  ]
}
```

### What Each Permission Does

- **`s3:GetObject`** - Download files from the bucket (read `transactions.csv`)
- **`s3:PutObject`** - Upload files to the bucket (save `transactions.csv`)
- **`s3:ListBucket`** - List files in the bucket (verify bucket exists and see contents)

## How to Apply This Policy

### Option 1: Via AWS Console (Easiest)

1. **Go to IAM Console**
   - Navigate to: https://console.aws.amazon.com/iam/

2. **Find Your User**
   - Click "Users" in the left sidebar
   - Search for and click on `IAMUSER`

3. **Add Inline Policy**
   - Click the "Add permissions" button
   - Select "Create inline policy"
   - Click the "JSON" tab
   - Paste the policy above
   - Click "Review policy"
   - Name it: `PortfolioManagerS3Access`
   - Click "Create policy"

### Option 2: Via AWS CLI

```bash
# Create a file named policy.json with the policy above, then run:
aws iam put-user-policy \
  --user-name IAMUSER \
  --policy-name PortfolioManagerS3Access \
  --policy-document file://policy.json
```

### Option 3: Attach Managed Policy (If Available)

If your organization has a managed policy for S3 access:

```bash
aws iam attach-user-policy \
  --user-name IAMUSER \
  --policy-arn arn:aws:iam::aws:policy/AmazonS3FullAccess
```

**Note**: This gives full S3 access. The inline policy above is more secure.

## Does the Bucket Exist?

To check if the bucket exists, try one of these:

### Via AWS Console
1. Go to: https://s3.console.aws.amazon.com/s3/home?region=eu-north-1
2. Look for bucket named `BUCKETNAME`

### Via AWS CLI (if you have S3 list permission)
```bash
aws s3 ls s3://BUCKETNAME/ --region eu-north-1
```

## Create the Bucket (If It Doesn't Exist)

### Via AWS Console
1. Go to S3 Console: https://s3.console.aws.amazon.com/s3/home?region=eu-north-1
2. Click "Create bucket"
3. Bucket name: `BUCKETNAME`
4. Region: `Europe (Stockholm) eu-north-1`
5. Keep all default settings (private bucket)
6. Click "Create bucket"

### Via AWS CLI
```bash
aws s3 mb s3://BUCKETNAME --region eu-north-1
```

## Verify Permissions

After applying the policy, test again:

```bash
python3 s3_helper.py test
```

You should see:
```
✓ Successfully connected to AWS
✓ Bucket 'BUCKETNAME' exists and is accessible
✓ Read permission verified
✓ Bucket configured correctly
```

## Troubleshooting

### Still Getting Access Denied?

1. **Wait a minute** - IAM changes can take up to 60 seconds to propagate
2. **Check the region** - Make sure the bucket is in `eu-north-1`
3. **Check the bucket name** - Verify spelling: `BUCKETNAME`
4. **Check the policy** - Ensure the ARNs match exactly

### Bucket Doesn't Exist?

Create it using one of the methods above, then apply the IAM policy.

### Don't Have Permission to Modify IAM?

Contact your AWS administrator and share this policy document with them.

## Security Best Practices

1. **Use the minimal policy** (above) - Don't grant full S3 access
2. **Enable bucket versioning** - Protect against accidental deletions
3. **Enable bucket encryption** - Encrypt data at rest
4. **Use MFA** - Enable multi-factor authentication for AWS console
5. **Rotate credentials** - Regularly rotate access keys

## Alternative: Use a Different User

If you can't modify the `IAMUSER` user, you can:

1. Create a new IAM user specifically for portfolio management
2. Give it the minimal policy above
3. Configure new credentials:
   ```bash
   aws configure --profile portfolio
   # Enter new credentials
   ```
4. Update your `.env` file to use the profile:
   ```bash
   AWS_PROFILE=portfolio
   ```

## Summary

**To fix the current issue:**

1. Verify bucket `BUCKETNAME` exists in region `eu-north-1`
2. If not, create it
3. Apply the IAM policy above to user `IAMUSER`
4. Wait 60 seconds
5. Test: `python3 s3_helper.py test`

---

Need help? Check the AWS IAM documentation:
- https://docs.aws.amazon.com/IAM/latest/UserGuide/access_policies.html
- https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-access-control.html
