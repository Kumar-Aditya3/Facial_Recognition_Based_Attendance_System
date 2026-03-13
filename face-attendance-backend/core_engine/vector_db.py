import numpy as np
import pickle
import os
import time
from datetime import datetime
import re


def _norm_user_id(value: str) -> str:
    value = (value or "").strip().lower()
    value = re.sub(r"\s+", "_", value)
    value = re.sub(r"[^a-z0-9_\-\.]", "", value)
    return value


def _norm_roll_no(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


def _norm_email(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip().lower()
    return value or None

class VectorDB:
    def __init__(self, storage_path="users_db.pkl"):
        self.storage_path = storage_path
        # Enhanced Schema: {user_id: {
        #   "name": str, 
        #   "gallery": [(emb, score), ...] (top 50),
        #   "centroid": np.array (mean of 50),
        #   "created_at": timestamp,
        #   "embedding_count": int,
        #   "avg_quality": float
        # }}
        self.users = self._load_from_disk()

    def _normalize(self, embedding):
        norm = np.linalg.norm(embedding)
        return embedding / norm if norm > 0 else embedding

    def _calculate_centroid(self, gallery):
        """Creates a single 'Master Embedding' from the top samples (mean of up to 50)."""
        if not gallery:
            return None
        embeddings = [item[0] for item in gallery]
        mean_emb = np.mean(embeddings, axis=0)
        return self._normalize(mean_emb)

    def _calculate_stats(self, gallery):
        """Calculate statistics for the gallery."""
        if not gallery:
            return 0, 0.0
        
        scores = [item[1] for item in gallery]
        embedding_count = len(gallery)
        avg_quality = float(np.mean(scores))
        return embedding_count, avg_quality

    def add_user_multiple(self, embeddings_with_scores, name, roll_no: str | None = None, email: str | None = None, user_id: str | None = None):
        """Registration & Gallery Management (Mean of Top 50 by quality)."""
        roll_no = _norm_roll_no(roll_no)
        email = _norm_email(email)
        if user_id:
            user_id = _norm_user_id(user_id)
        elif roll_no:
            user_id = _norm_user_id(roll_no)
        else:
            user_id = _norm_user_id(name)
        new_entries = [(self._normalize(e), q) for e, q in embeddings_with_scores]

        if user_id not in self.users:
            self.users[user_id] = {
                "name": name, 
                "roll_no": roll_no,
                "email": email,
                "gallery": [],
                "created_at": datetime.now().isoformat(),
                "embedding_count": 0,
                "avg_quality": 0.0
            }
        else:
            # Preserve existing roll_no/email unless explicitly provided.
            if roll_no is not None:
                self.users[user_id]["roll_no"] = roll_no
            if email is not None:
                self.users[user_id]["email"] = email
            # Keep name up to date if provided.
            if name:
                self.users[user_id]["name"] = name
        
        # Merge and keep Top 50 by quality score
        self.users[user_id]["gallery"].extend(new_entries)
        self.users[user_id]["gallery"] = sorted(
            self.users[user_id]["gallery"], 
            key=lambda x: x[1], 
            reverse=True
        )[:50]
        
        # Update statistics
        embedding_count, avg_quality = self._calculate_stats(self.users[user_id]["gallery"])
        self.users[user_id]["embedding_count"] = embedding_count
        self.users[user_id]["avg_quality"] = avg_quality
        
        # Update the 'Master Centroid' for fast searching (mean of top 50)
        self.users[user_id]["centroid"] = self._calculate_centroid(self.users[user_id]["gallery"])
        
        self._save_to_disk()
        return user_id

    def search(self, query_embedding, threshold=0.45):
        """Fast Search: Matches query against the Centroid of each user.
        Returns: (user_id, similarity, is_match)"""
        if not self.users:
            return "unknown", 0.0, False

        query_emb = self._normalize(query_embedding)
        best_match = "unknown"
        max_sim = -1.0
        
        for uid, data in self.users.items():
            centroid = data.get("centroid")
            if centroid is not None:
                similarity = np.dot(centroid, query_emb)
                if similarity > max_sim:
                    max_sim = similarity
                    best_match = uid
        
        is_match = float(max_sim) > threshold
        return best_match, float(max_sim), is_match
    
    def search_top_k(self, query_embedding, k=5):
        """Return top K matches with scores."""
        if not self.users:
            return []
        
        query_emb = self._normalize(query_embedding)
        matches = []
        
        for uid, data in self.users.items():
            centroid = data.get("centroid")
            if centroid is not None:
                similarity = np.dot(centroid, query_emb)
                matches.append((uid, data["name"], float(similarity)))
        
        matches.sort(key=lambda x: x[2], reverse=True)
        return matches[:k]
    
    def get_user(self, user_id):
        """Get user profile and statistics."""
        if user_id not in self.users:
            return None
        
        user = self.users[user_id]
        return {
            "user_id": user_id,
            "name": user["name"],
            "roll_no": user.get("roll_no"),
            "email": user.get("email"),
            "embedding_count": user["embedding_count"],
            "avg_quality": round(user["avg_quality"], 4),
            "created_at": user["created_at"],
            "gallery_size": len(user["gallery"])
        }
    
    def list_users(self):
        """List all users with statistics."""
        users = []
        for user_id, user in self.users.items():
            users.append({
                "user_id": user_id,
                "name": user["name"],
                "roll_no": user.get("roll_no"),
                "email": user.get("email"),
                "embedding_count": user["embedding_count"],
                "avg_quality": round(user["avg_quality"], 4),
                "created_at": user["created_at"],
                "gallery_size": len(user["gallery"])
            })
        return users

    def update_user_details(self, user_id: str, *, name: str | None = None, roll_no: str | None = None, email: str | None = None) -> bool:
        if user_id not in self.users:
            return False
        if name is not None:
            name = name.strip()
            if name:
                self.users[user_id]["name"] = name
        if roll_no is not None:
            self.users[user_id]["roll_no"] = _norm_roll_no(roll_no)
        if email is not None:
            self.users[user_id]["email"] = _norm_email(email)
        self._save_to_disk()
        return True

    def search_users(self, *, roll_no: str | None = None, email: str | None = None, name: str | None = None, limit: int = 50):
        roll_no = _norm_roll_no(roll_no)
        email = _norm_email(email)
        name_q = (name or "").strip().lower() or None
        results = []
        for user_id, user in self.users.items():
            if roll_no and (user.get("roll_no") or "").strip() != roll_no:
                continue
            if email and (user.get("email") or "").strip().lower() != email:
                continue
            if name_q and name_q not in (user.get("name") or "").lower():
                continue
            results.append(self.get_user(user_id))
            if len(results) >= max(1, int(limit)):
                break
        return results
    
    def delete_user(self, user_id):
        """Delete a user and their embeddings."""
        if user_id in self.users:
            del self.users[user_id]
            self._save_to_disk()
            return True
        return False
    
    def get_gallery(self, user_id):
        """Get user's embedding gallery with quality scores."""
        if user_id not in self.users:
            return None
        
        gallery = []
        for i, (emb, score) in enumerate(self.users[user_id]["gallery"]):
            gallery.append({
                "index": i,
                "quality_score": round(float(score), 4),
                "embedding_size": len(emb) if isinstance(emb, (list, np.ndarray)) else 0
            })
        return gallery
    
    def delete_embedding(self, user_id, embedding_index):
        """Remove a specific embedding from user's gallery."""
        if user_id not in self.users or embedding_index >= len(self.users[user_id]["gallery"]):
            return False
        
        self.users[user_id]["gallery"].pop(embedding_index)
        
        # Recalculate centroid and stats
        embedding_count, avg_quality = self._calculate_stats(self.users[user_id]["gallery"])
        self.users[user_id]["embedding_count"] = embedding_count
        self.users[user_id]["avg_quality"] = avg_quality
        self.users[user_id]["centroid"] = self._calculate_centroid(self.users[user_id]["gallery"])
        
        self._save_to_disk()
        return True

    def update_embedding_from_recognition(self, user_id, new_embedding, confidence_score, allow_frequent_updates=False):
        """Update user's embedding gallery from high-confidence recognition.
        
        Args:
            user_id: User to update
            new_embedding: New embedding from recognition
            confidence_score: Confidence/similarity score (0-1)
            allow_frequent_updates: If False, only update once per day max
            
        Returns:
            {"status": str, "updated": bool, "message": str, "new_avg_quality": float}
        """
        if user_id not in self.users:
            return {"status": "error", "updated": False, "message": f"User {user_id} not found"}
        
        if confidence_score < 0.5:
            return {"status": "error", "updated": False, "message": f"Confidence {confidence_score} too low (minimum 0.5)"}
        
        # Check frequency control (max 1 update per day per user)
        if not allow_frequent_updates:
            user_data = self.users[user_id]
            last_update = user_data.get("last_embedding_update", "")
            
            if last_update:
                last_dt = datetime.fromisoformat(last_update)
                now = datetime.now()
                time_diff = (now - last_dt).total_seconds()
                
                if time_diff < 86400:  # 24 hours in seconds
                    hours_remaining = (86400 - time_diff) / 3600
                    return {
                        "status": "rate_limited",
                        "updated": False,
                        "message": f"Update rate-limited. Next update available in {hours_remaining:.1f} hours",
                        "hours_until_next_update": round(hours_remaining, 1)
                    }
        
        # Add new embedding to gallery (treat high-confidence recognition as quality score)
        normalized = self._normalize(new_embedding)
        self.users[user_id]["gallery"].append((normalized, float(confidence_score)))
        
        # Keep top 50 by quality
        self.users[user_id]["gallery"] = sorted(
            self.users[user_id]["gallery"],
            key=lambda x: x[1],
            reverse=True
        )[:50]
        
        # Update statistics and centroid
        embedding_count, avg_quality = self._calculate_stats(self.users[user_id]["gallery"])
        self.users[user_id]["embedding_count"] = embedding_count
        self.users[user_id]["avg_quality"] = avg_quality
        self.users[user_id]["centroid"] = self._calculate_centroid(self.users[user_id]["gallery"])
        self.users[user_id]["last_embedding_update"] = datetime.now().isoformat()
        
        self._save_to_disk()
        
        return {
            "status": "success",
            "updated": True,
            "message": f"Embedding updated for {self.users[user_id]['name']}",
            "new_avg_quality": round(float(avg_quality), 4),
            "new_embedding_count": embedding_count
        }

    def _save_to_disk(self):
        # Convert numpy arrays to lists for proper pickling
        save_data = {}
        for uid, data in self.users.items():
            save_data[uid] = {
                "name": data["name"],
                "roll_no": data.get("roll_no"),
                "email": data.get("email"),
                "gallery": [(emb.tolist() if isinstance(emb, np.ndarray) else emb, score) for emb, score in data["gallery"]],
                "centroid": data["centroid"].tolist() if isinstance(data["centroid"], np.ndarray) else data["centroid"],
                "created_at": data.get("created_at", datetime.now().isoformat()),
                "embedding_count": data.get("embedding_count", 0),
                "avg_quality": data.get("avg_quality", 0.0)
            }
        lock_path = f"{self.storage_path}.lock"
        start = time.time()
        lock_acquired = False
        while time.time() - start < 5.0:
            try:
                fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.close(fd)
                lock_acquired = True
                break
            except FileExistsError:
                time.sleep(0.1)

        if not lock_acquired:
            raise RuntimeError(f"Could not acquire lock for {self.storage_path}")

        tmp_path = f"{self.storage_path}.tmp.{os.getpid()}.{int(time.time() * 1000)}"
        try:
            with open(tmp_path, "wb") as f:
                pickle.dump(save_data, f)
            for _ in range(5):
                try:
                    os.replace(tmp_path, self.storage_path)
                    tmp_path = None
                    break
                except PermissionError:
                    time.sleep(0.1)
                    try:
                        os.remove(self.storage_path)
                    except Exception:
                        pass
            if tmp_path:
                raise PermissionError(f"Unable to update {self.storage_path}")
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except Exception:
                    pass
            try:
                os.remove(lock_path)
            except Exception:
                pass

    def _load_from_disk(self):
        if os.path.exists(self.storage_path):
            with open(self.storage_path, "rb") as f:
                data = pickle.load(f)
            # Convert lists back to numpy arrays
            for uid, user_data in data.items():
                user_data["gallery"] = [(np.array(emb), score) for emb, score in user_data["gallery"]]
                user_data["centroid"] = np.array(user_data["centroid"]) if user_data["centroid"] is not None else None
                # Ensure all fields exist
                if "created_at" not in user_data:
                    user_data["created_at"] = datetime.now().isoformat()
                if "embedding_count" not in user_data:
                    user_data["embedding_count"] = len(user_data["gallery"])
                if "avg_quality" not in user_data:
                    _, user_data["avg_quality"] = self._calculate_stats(user_data["gallery"])
                if "roll_no" not in user_data:
                    user_data["roll_no"] = None
                if "email" not in user_data:
                    user_data["email"] = None
            return data
        return {}
