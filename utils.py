 
from jose import jwt,JWTError
from config import setting

token_info=setting.get_token_congigurations()

from fastapi import HTTPException,status,Request,Depends
from fastapi.responses import JSONResponse
 
 
# from users.database import get_db
 
 
from fastapi.security import OAuth2PasswordBearer
 


oauth2scheme=OAuth2PasswordBearer(tokenUrl='http://127.0.0.1:8009/auth/login')

def verify_token(auth_header: str) -> str:
     
    print(auth_header)
    if not auth_header:
        raise HTTPException(status_code=404, detail="Invalid authorization header")
    return check_token(auth_header)  

def check_token(token):
    try:
        payload=jwt.decode(token,setting.JWT_SECRET,algorithms=[setting.JWT_ALGORITHM])
    except JWTError:
        return None
    print(payload)
    return payload

 

def get_curr_user(token: str = Depends(oauth2scheme)):
    token_data = verify_token(token)

    if not token_data or "user_id" not in token_data:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid token"
        )
    
    return token_data["user_id"]