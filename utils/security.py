from passlib.context import CryptContext

# 依赖 bcrypt<=4.0.1, bcrypt 5.x 与 passlib 1.7.4 不兼容
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def get_hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(password: str, hashed: str):
    try:
        return pwd_context.verify(password, hashed)
    except ValueError:
        return False
