import os
import time
import sqlite3
import logging
from typing import List, Optional, Tuple
from pathlib import Path
import chromadb
from chromadb.api.models.Collection import Collection
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
import ollama

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

class DatabaseManager:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._init_db()

    def _init_db(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS processing_queue (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    file_path TEXT UNIQUE,
                    status TEXT DEFAULT 'pending',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

    def enqueue_file(self, file_path: str) -> None:
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    "INSERT OR IGNORE INTO processing_queue (file_path) VALUES (?)",
                    (file_path,)
                )
        except sqlite3.Error as e:
            logging.error(f"Database error during enqueue: {e}")

    def get_next_pending(self) -> Optional[Tuple[int, str]]:
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                "SELECT id, file_path FROM processing_queue WHERE status = 'pending' LIMIT 1"
            )
            return cursor.fetchone()

    def update_task_status(self, task_id: int, status: str) -> None:
        """Updates task status with validation. Valid statuses: 'pending', 'completed', 'failed', 'processing', 'abandoned'."""
        valid_statuses = {'pending', 'completed', 'failed', 'processing', 'abandoned'}
        if status not in valid_statuses:
            logging.warning(f"Invalid status '{status}' for task {task_id}. Ignoring.")
            return
        
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    "UPDATE processing_queue SET status = ? WHERE id = ?",
                    (status, task_id)
                )
                logging.debug(f"Task {task_id} status updated to '{status}'")
        except sqlite3.Error as e:
            logging.error(f"Database error updating task {task_id} status: {e}")

    def reset_incomplete_tasks(self) -> int:
        """Resets all incomplete tasks (non-'completed') back to 'pending' for retry."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute(
                    "UPDATE processing_queue SET status = 'pending' WHERE status != 'completed'"
                )
                affected_rows = cursor.rowcount
                logging.info(f"Recovery: Reset {affected_rows} incomplete task(s) to pending status")
                return affected_rows
        except sqlite3.Error as e:
            logging.error(f"Database error during recovery: {e}")
            return 0

class AIProcessor:
    def __init__(self, vision_model: str, embed_model: str):
        self.vision_model = vision_model
        self.embed_model = embed_model

    def process_image(self, file_path: str) -> Tuple[str, List[float]]:
        # Vision analysis to generate descriptive text
        vision_res = ollama.generate(
            model=self.vision_model,
            images=[file_path],
            prompt="Analyze this screenshot. Describe UI elements, text, and visual context.",
            keep_alive=0
        )
        description = vision_res["response"]

        # Generate embedding from description
        embed_res = ollama.embeddings(
            model=self.embed_model,
            prompt=description,
            keep_alive=0
        )
        embedding = embed_res["embedding"]

        return description, embedding

class ScreenshotHandler(FileSystemEventHandler):
    def __init__(self, db_manager: DatabaseManager):
        self.db_manager = db_manager

    def on_created(self, event):
        if not event.is_directory and event.src_path.lower().endswith((".png", ".jpg", ".jpeg")):
            logging.info(f"New file detected: {event.src_path}")
            self.db_manager.enqueue_file(event.src_path)

class IndexerService:
    def __init__(self, watch_dir: str, db_path: str, chroma_path: str):
        self.watch_dir = os.path.abspath(watch_dir)
        self.db_manager = DatabaseManager(db_path)
        self.ai_processor = AIProcessor(
            vision_model="moondream", 
            embed_model="nomic-embed-text"
        )
        
        self.chroma_client = chromadb.PersistentClient(path=chroma_path)
        self.collection = self.chroma_client.get_or_create_collection(name="screenshots")

    def sync_and_recover(self) -> None:
        """Startup sweep: identify files added while offline and recover incomplete tasks."""
        if not os.path.exists(self.watch_dir):
            os.makedirs(self.watch_dir)
            logging.info(f"Created watch directory: {self.watch_dir}")
        
        logging.info("Synchronizing filesystem and recovering incomplete tasks...")
        
        # Reset any incomplete tasks from previous runs
        self._recovery_count = self.db_manager.reset_incomplete_tasks()
        
        # Discover new files since last run
        for root, _, files in os.walk(self.watch_dir):
            for file in files:
                if file.lower().endswith((".png", ".jpg", ".jpeg")):
                    self.db_manager.enqueue_file(os.path.join(root, file))
        
        if self._recovery_count > 0:
            logging.info(f"Service recovery complete. {self._recovery_count} task(s) re-queued for processing.")

    def _check_ollama_connectivity(self) -> bool:
        """Pre-flight connectivity check for the worker loop."""
        try:
            ollama.list()
            return True
        except Exception as e:
            logging.warning(f"Ollama service unreachable: {e}. Will retry in 5 seconds...")
            return False

    def run_worker(self) -> None:
        """Main consumer loop with connectivity guard and automatic retry."""
        while True:
            # Connectivity guard: ensure Ollama is available before processing
            if not self._check_ollama_connectivity():
                time.sleep(5)
                continue
            
            task = self.db_manager.get_next_pending()
            if task:
                task_id, file_path = task
                # Sanity check: verify file exists before attempting to process
                if not os.path.exists(file_path):
                    logging.warning(f"Task {task_id} skipped: File no longer exists at {file_path}")
                    self.db_manager.update_task_status(task_id, "abandoned")
                    continue
                
                try:
                    logging.info(f"Processing task {task_id}: {file_path}")
                    description, embedding = self.ai_processor.process_image(file_path)
                    
                    self.collection.add(
                        ids=[str(task_id)],
                        embeddings=[embedding],
                        documents=[description],
                        metadatas=[{"file_path": file_path}]
                    )
                    
                    self.db_manager.update_task_status(task_id, "completed")
                    logging.info(f"Task {task_id} indexed successfully")
                except Exception as e:
                    logging.error(f"Error processing task {task_id}: {e}")
                    self.db_manager.update_task_status(task_id, "failed")
            else:
                time.sleep(2)

    def start(self) -> None:
        self.sync_and_recover()
        
        observer = Observer()
        observer.schedule(ScreenshotHandler(self.db_manager), self.watch_dir, recursive=False)
        observer.start()
        
        logging.info(f"Monitoring started on: {self.watch_dir}")
        try:
            self.run_worker()
        except KeyboardInterrupt:
            observer.stop()
            logging.info("Service shutting down")
        observer.join()

def check_ollama_status() -> bool:
    """Verifies that the Ollama service is reachable before starting."""
    try:
        ollama.list()
        return True
    except Exception:
        logging.error("Ollama service is not running. Please run 'ollama serve' first.")
        return False

if __name__ == "__main__":
    project_root = Path(__file__).resolve().parent.parent

    if not check_ollama_status():
        exit(1)

    service = IndexerService(
        watch_dir=str(project_root / "MyScreenshots"),
        db_path=str(project_root / "queue.db"),
        chroma_path=str(project_root / "chroma_db")
    )
    
    # Ensures the system processes existing backlog before starting the watcher
    service.start()
