# Copyright 2026 Binhex <https://www.binhex.cloud>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import json
import logging
import os
import re
import shutil
import tempfile

from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)
_UPLOAD_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{8,64}$")


class SocialMediaChunkUploadController(http.Controller):
    @http.route(
        "/social_media/upload_video_chunk",
        type="http",
        auth="user",
        methods=["POST"],
        csrf=True,
    )
    def upload_video_chunk(
        self,
        upload_id="",
        chunk_index=0,
        total_chunks=1,
        filename="video.mp4",
        mimetype="video/mp4",
        res_model="",
        res_id=0,
        **kwargs,
    ):
        try:
            if not _UPLOAD_ID_RE.match(upload_id or ""):
                return request.make_json_response(
                    {"error": "Invalid upload_id"}, status=400
                )

            try:
                idx = int(chunk_index)
                total = int(total_chunks)
                parsed_res_id = int(res_id) if res_id else 0
            except (TypeError, ValueError):
                return request.make_json_response(
                    {"error": "Invalid chunk parameters"}, status=400
                )

            if idx < 0 or total < 1 or idx >= total or total > 4096:
                return request.make_json_response(
                    {"error": "Chunk index out of range"}, status=400
                )

            ufile = request.httprequest.files.get("ufile")
            if not ufile:
                return request.make_json_response(
                    {"error": "Missing chunk file"}, status=400
                )

            chunk_dir = os.path.join(
                tempfile.gettempdir(),
                f"odoo_social_chunk_{request.env.uid}_{upload_id}",
            )
            os.makedirs(chunk_dir, exist_ok=True)
            part_path = os.path.join(chunk_dir, f"{idx:06d}.part")
            ufile.save(part_path)

            if idx < total - 1:
                return request.make_json_response(
                    {"status": "chunk_received", "chunk_index": idx}
                )

            try:
                parts = []
                for part_idx in range(total):
                    p = os.path.join(chunk_dir, f"{part_idx:06d}.part")
                    if not os.path.exists(p):
                        return request.make_json_response(
                            {"error": f"Missing chunk {part_idx}"}, status=400
                        )
                    with open(p, "rb") as fh:
                        parts.append(fh.read())
                raw_bytes = b"".join(parts)

                safe_name = os.path.basename(filename or "video.mp4") or "video.mp4"
                base_name = os.path.splitext(safe_name)[0] or "video"

                cover_att = None
                cover_ufile = request.httprequest.files.get("cover_ufile")
                if cover_ufile:
                    cover_bytes = cover_ufile.read()
                    if cover_bytes:
                        cover_att = request.env["ir.attachment"].create(
                            {
                                "name": f"{base_name}_cover.jpg",
                                "raw": cover_bytes,
                                "mimetype": "image/jpeg",
                                "res_model": res_model or False,
                                "res_id": parsed_res_id,
                            }
                        )

                att_vals = {
                    "name": safe_name,
                    "raw": raw_bytes,
                    "mimetype": mimetype or "application/octet-stream",
                    "res_model": res_model or False,
                    "res_id": parsed_res_id,
                }
                if cover_att and "social_cover_attachment_id" in request.env["ir.attachment"]._fields:
                    att_vals["social_cover_attachment_id"] = cover_att.id

                attachment = request.env["ir.attachment"].create(att_vals)
                payload = [
                    {
                        "id": attachment.id,
                        "name": attachment.name,
                        "mimetype": attachment.mimetype,
                        "size": attachment.file_size,
                    }
                ]
                return request.make_response(
                    json.dumps(payload),
                    headers=[("Content-Type", "application/json")],
                )
            finally:
                shutil.rmtree(chunk_dir, ignore_errors=True)
        except Exception as exc:
            _logger.exception("Error in /social_media/upload_video_chunk")
            return request.make_json_response({"error": str(exc)}, status=500)
