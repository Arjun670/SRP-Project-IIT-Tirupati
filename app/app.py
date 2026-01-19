import os, shutil, tempfile, numpy as np
import tensorflow as tf
from PIL import Image
from fastapi import FastAPI, HTTPException, File, UploadFile, Form, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from contextlib import asynccontextmanager

from app.images import imagekit
from app.DB import Post, create_db_and_tables, get_async_session, User
from app.users import auth_backend, current_active_user, fastapi_users
from app.schemas import UserRead, UserCreate, UserUpdate
from imagekitio.models.UploadFileRequestOptions import UploadFileRequestOptions

# Add this to map predictions to Cures/Chemicals
CLASS_NAMES = [
    'Bacterial Blight', 'Bacterial Streak', 'Bakanae', 'Brown Spot',
    'False Smut', 'Grassy Stunt Virus', 'Healthy', 'Hispa',
    'Leaf Blast', 'Leaf Scald', 'Leaf Smut', 'Narrow Brown Spot',
    'Neak Blast', 'Ragged Stunt Virus', 'Sheath Blight', 'Sheath Rot',
    'Stem Rot', 'Tungro'
]
# Real treatment data based on Integrated Pest Management (IPM) standards
TREATMENT_MAP = {
    "Bacterial Blight": {"cure": "Drain the field. Avoid high nitrogen.", "chemical": "Copper Hydroxide or Streptomycin."},
    "Bacterial Streak": {"cure": "Keep water levels low. Remove infected straw.", "chemical": "Copper-based fungicides."},
    "Bakanae": {"cure": "Use clean seeds. Pull out elongated, pale seedlings.", "chemical": "Seed treatment with Benomyl or Carbendazim."},
    "Brown Spot": {"cure": "Improve soil fertility (Potassium). Proper irrigation.", "chemical": "Mancozeb or Iprobenfos."},
    "False Smut": {"cure": "Remove infected panicles. Use certified seeds.", "chemical": "Copper Oxychloride or Propiconazole."},
    "Grassy Stunt Virus": {"cure": "Control the Brown Plant Hopper (vector).", "chemical": "No direct chemical; treat the hoppers."},
    "Healthy": {"cure": "Continue regular monitoring.", "chemical": "None needed."},
    "Hispa": {"cure": "Manual leaf tip clipping. Hand pick bugs.", "chemical": "Triazophos or Chlorpyrifos."},
    "Leaf Blast": {"cure": "Avoid excessive nitrogen. Maintain water levels.", "chemical": "Tricyclazole or Carbendazim."},
    "Leaf Scald": {"cure": "Proper spacing for aeration. Remove crop debris.", "chemical": "Benomyl or Thiophanate-methyl."},
    "Leaf Smut": {"cure": "Usually minor; no action needed. Balanced fertilizer.", "chemical": "Rarely requires chemicals."},
    "Narrow Brown Spot": {"cure": "Use resistant varieties. Potassium fertilization.", "chemical": "Propiconazole or Benomyl."},
    "Neak Blast": {"cure": "Avoid late planting. Water management.", "chemical": "Tricyclazole or Edifenphos."},
    "Ragged Stunt Virus": {"cure": "Manage Brown Plant Hopper populations.", "chemical": "None; control vectors with Imidacloprid."},
    "Sheath Blight": {"cure": "Reduce plant density. Avoid over-fertilization.", "chemical": "Hexaconazole or Validamycin."},
    "Sheath Rot": {"cure": "Remove weeds and alternate hosts.", "chemical": "Carbendazim or Mancozeb."},
    "Stem Rot": {"cure": "Drain field to dry soil. Burn infected straw.", "chemical": "Fentin acetate or Thiophanate-methyl."},
    "Tungro": {"cure": "Remove infected plants. Manage Green Leaf Hoppers.", "chemical": "Treat hoppers with Buprofezin."},
    "default": {"cure": "Monitor health and water.", "chemical": "Consult an expert."}
}

# These match the folders we created for your dataset


MODEL_PATH = r"D:\fast api\disease_detection.keras"
IMG_SIZE = (128,128)

try:
    model = tf.keras.models.load_model(MODEL_PATH)
except Exception as e:
    model = None


def get_prediction(image_path: str):
    img = Image.open(image_path).convert('RGB').resize(IMG_SIZE)
    img_array = tf.keras.preprocessing.image.img_to_array(img)
    img_array = np.expand_dims(img_array, axis=0)
    predictions = model.predict(img_array)
    return CLASS_NAMES[np.argmax(predictions[0])]


@asynccontextmanager
async def lifespan(app: FastAPI):
    await create_db_and_tables()
    yield


app = FastAPI(lifespan=lifespan)

# Auth Routes
app.include_router(fastapi_users.get_auth_router(auth_backend), prefix='/auth/jwt', tags=["auth"])
app.include_router(fastapi_users.get_register_router(UserRead, UserCreate), prefix="/auth", tags=["auth"])
app.include_router(fastapi_users.get_users_router(UserRead, UserUpdate),prefix="/auth",tags=["users"])


@app.post("/upload")
async def upload_and_analyze(
        file: UploadFile = File(...),
        caption: str = Form(""),
        user: User = Depends(current_active_user),  # Use authenticated user
        session: AsyncSession = Depends(get_async_session)
):
    if not model: raise HTTPException(status_code=500, detail="Model offline")

    with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(file.filename)[1]) as temp_file:
        shutil.copyfileobj(file.file, temp_file)
        temp_path = temp_file.name

    try:
        prediction = get_prediction(temp_path)

        # Upload to ImageKit
        with open(temp_path, "rb") as img_file:
            up = imagekit.upload_file(file=img_file, file_name=file.filename,
                                      options=UploadFileRequestOptions(folder="/plants/"))

        # Save to DB
        new_post = Post(user_id=user.id, caption=caption, url=up.url,
                        file_type="image", file_name=up.name, file_id=up.file_id,
                        disease_type=prediction)
        session.add(new_post)
        await session.commit()

        # Get treatment info
        treatment = TREATMENT_MAP.get(prediction, TREATMENT_MAP["default"])

        return {"status": "success", "prediction": prediction, **treatment}
    finally:
        if os.path.exists(temp_path): os.unlink(temp_path)

@app.get("/feed")
async def get_feed(session: AsyncSession = Depends(get_async_session)):
    """Fetch all community posts"""
    result = await session.execute(select(Post).order_by(Post.created_at.desc()))
    posts = result.scalars().all()
    return {"posts": posts}