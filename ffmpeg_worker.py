from config import setting
 

import requests
from config import setting

def get_b2_download_token(user_id:int) -> str:
    """
    Calls b2_get_download_authorization to generate a signed token for accessing HLS chunks and manifest.

    Args:
        video_id (str): Unique video ID
        quality (str): Resolution quality (e.g., '480p')

    Returns:
        str: Authorization token to append to B2 URLs
    """
    # Step 1: Authorize account
    auth_resp = requests.get(
        "https://api.backblazeb2.com/b2api/v2/b2_authorize_account",
        auth=(setting.get_bucket_access_key(), setting.get_bucket_secret_key())
    )
    auth_resp.raise_for_status()
    auth = auth_resp.json()
    token = auth["authorizationToken"]

    # Step 2: Request download token
    token_resp = requests.post(
        f"{auth['apiUrl']}/b2api/v2/b2_get_download_authorization",
        headers={"Authorization": token},
        json={
            "bucketId": setting.get_bucket_id(),
            "fileNamePrefix": f"/users/{user_id}/{user_id}.jpg",
            "validDurationInSeconds": 31536000  # 1 hour validity
        }
    )
    token_resp.raise_for_status()
    token_data = token_resp.json()
    return token_data["authorizationToken"]


def generate_b2_manifest(user_id:int):
    
   
    """
    Creates a manifest with absolute Backblaze URLs + signed token.
    """
    token = get_b2_download_token(user_id)

     

         
    b2_url =f"https://f005.backblazeb2.com/file/{setting.get_bucket_name()}/users/{user_id}/{user_id}.jpg"
                
    return b2_url,token

 