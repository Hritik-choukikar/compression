import boto3
from botocore.client import Config
from config import setting





def get_bucket_client():
    return boto3.client('s3',config=Config(signature_version="s3v4"),
                        endpoint_url=setting.get_bucket_endpoint(),
                        aws_access_key_id=setting.get_bucket_access_key(),
                        aws_secret_access_key=setting.get_bucket_secret_key(),
                        region_name="us-east-1"
                        )