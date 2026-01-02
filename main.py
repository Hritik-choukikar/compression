from fastapi import FastAPI, Request, BackgroundTasks,HTTPException,Depends
import tempfile,os
from ffmpeg_worker import generate_b2_manifest 
import subprocess,shutil
from connect import get_bucket_client
from config import setting
from fastapi.middleware.cors import CORSMiddleware
import math
import requests
from jose import jwt
from utils import verify_token,get_curr_user
 
from fastapi.responses import JSONResponse

app = FastAPI()
 
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5500","http://127.0.0.1:5500","http://localhost:8009","http://127.0.0.1:8009","http://localhost:8005","http://127.0.0.1:8005","http://localhost:8006","http://127.0.0.1:8006","http://127.0.0.1:8008"],  # Or specify your frontend origin like ["http://localhost:3000"]
    allow_credentials=True,
    allow_methods=["*"],  # Or ["POST"] if you want to restrict
    allow_headers=["*"]
)


ffmpeg_path = r"C:\Users\hriti\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-8.0-full_build\bin\ffmpeg.exe"

s3=get_bucket_client()


@app.get("/")
def root():
    return {"hey":"connected"}

 

@app.post("/upload-chunk")
async def upload_chunk(request: Request,curr_user:int=Depends(get_curr_user)):
    headers = request.headers
     
     
    user_id=curr_user
    print(user_id)
    video_id = headers["X-Video-ID"]
    print(video_id)
    
    chunk = await request.body()
    print(chunk)

    user_dir = os.path.join(tempfile.gettempdir(), str(user_id))
    os.makedirs(user_dir, exist_ok=True)

    # Build full path: /tmp/<user_id>/<video_id>_full.mp4
    full_path = os.path.join(user_dir, f"{video_id}_full.mp4")

    print(full_path)
    with open(full_path, "ab") as f:
        f.write(chunk)

    return {"status": user_id}

 

@app.post("/finalize-upload")
async def finalize_upload(request:Request,curr_user:int=Depends(get_curr_user)):
    data = await request.json()
    video_id = data["video_id"]

    headers = request.headers

    print("kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk",curr_user)
     
    user_id=curr_user

    user_dir = os.path.join(tempfile.gettempdir(), str(user_id))
    os.makedirs(user_dir, exist_ok=True)

    full_path = os.path.join(user_dir, f"{video_id}_full.mp4")
    segment_dir = os.path.join(user_dir, f"{video_id}_segments")
    manifest_path = os.path.join(segment_dir, "master.m3u8")
    os.makedirs(segment_dir, exist_ok=True)

    try:
        # FFmpeg sequential chunk generation (segment muxer)
        segment_pattern = os.path.join(segment_dir, "chunk_%03d.ts")
        print("segg",segment_pattern)
        ffmpeg_cmd = [
            ffmpeg_path, "-i", full_path,
            "-vf", "scale=854:480", "-c:v", "libx264", "-preset", "fast",
            "-c:a", "aac", "-b:a", "128k",
            "-f", "segment", "-segment_time", "2", "-reset_timestamps", "1",
            "-segment_format", "mpegts",
            segment_pattern
        ]
        subprocess.run(ffmpeg_cmd, check=True)

        # Upload chunks sequentially and collect durations
        chunk_files = []
        chunk_durations = []
        i = 0
        while True:
            chunk_file = segment_pattern % i
            if not os.path.exists(chunk_file):
                break

            # get duration using ffprobe
            result = subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration",
                 "-of", "default=noprint_wrappers=1:nokey=1", chunk_file],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT
            )
            duration = float(result.stdout.decode().strip())

            s3.upload_file(
                chunk_file,
                setting.get_bucket_name(),
                f"users/{user_id}/videos/{video_id}/480p/{os.path.basename(chunk_file)}"
            )
            print(f"✅ Uploaded: {chunk_file}")
            chunk_files.append(os.path.basename(chunk_file))
            chunk_durations.append(duration)
            os.remove(chunk_file)  # cleanup after upload
            i += 1

        # Generate manifest with real durations
        target_duration = math.ceil(max(chunk_durations))
        with open(manifest_path, "w") as f:
            f.write("#EXTM3U\n")
            f.write("#EXT-X-VERSION:3\n")
            f.write(f"#EXT-X-TARGETDURATION:{target_duration}\n")
            f.write("#EXT-X-MEDIA-SEQUENCE:0\n")
            for chunk, duration in zip(chunk_files, chunk_durations):
                print("hey",duration)
                f.write(f"#EXTINF:{duration:.3f},\n")
                f.write(f"{chunk}\n")
            f.write("#EXT-X-ENDLIST\n")

        s3.upload_file(
            manifest_path,
            setting.get_bucket_name(),
            f"users/{user_id}/videos/{video_id}/480p/master.m3u8"
        )
        print("✅ Uploaded manifest with real durations")

        # Generate thumbnail
        thumbnail_path = os.path.join(tempfile.gettempdir(), f"{video_id}_thumbnail.jpg")
        subprocess.run([
    ffmpeg_path,
    "-ss", "00:00:02",   # capture at 2 seconds
    "-i", full_path,
    "-frames:v", "1",    # only one frame
    "-vf", "scale=300:150:force_original_aspect_ratio=decrease",
    "-q:v", "2",
    "-f", "image2",      # force single image muxer
    thumbnail_path
], check=True)
        s3.upload_file(
            thumbnail_path,
            setting.get_bucket_name(),
            f"users/{user_id}/videos/{video_id}/thumbnail.jpg"
        )
        print("✅ Uploaded thumbnail")

        return {"status": "video compressed, chunked sequentially, and uploaded"}

    except subprocess.CalledProcessError as e:
        print(f"❌ FFmpeg failed: {e}")
        return JSONResponse({"error": "FFmpeg processing failed"}, status_code=500)
    except Exception as e:
        print(f"❌ Upload failed: {e}")
        return JSONResponse({"error": str(e)}, status_code=500)
    finally:
        # Cleanup always
        if os.path.exists(full_path):
            os.remove(full_path)
        shutil.rmtree(segment_dir, ignore_errors=True)
