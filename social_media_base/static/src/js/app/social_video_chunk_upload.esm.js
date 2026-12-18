/** @odoo-module **/

import {patch} from "@web/core/utils/patch";
import {FileInput} from "@web/core/file_input/file_input";

const CHUNK_SIZE = 512 * 1024;
const CHUNK_THRESHOLD = 600 * 1024;

function generateUploadId() {
    const rand = Math.random().toString(36).slice(2, 10);
    return `${Date.now().toString(36)}_${rand}`;
}

function extractVideoCover(file) {
    return new Promise((resolve) => {
        if (!file || !(file.type || "").startsWith("video/")) {
            resolve(null);
            return;
        }
        const url = URL.createObjectURL(file);
        const video = document.createElement("video");
        let settled = false;

        const finish = (blob) => {
            if (settled) {
                return;
            }
            settled = true;
            clearTimeout(timer);
            URL.revokeObjectURL(url);
            video.removeAttribute("src");
            video.load();
            resolve(blob);
        };

        const timer = setTimeout(() => finish(null), 4000);

        video.preload = "metadata";
        video.muted = true;
        video.playsInline = true;

        video.onloadeddata = () => {
            try {
                video.currentTime = Math.min(0.5, (video.duration || 1) / 2);
            } catch {
                captureFrame();
            }
        };

        const captureFrame = () => {
            try {
                const vw = video.videoWidth || 720;
                const vh = video.videoHeight || 1280;
                const scale = vw > 1280 ? 1280 / vw : 1;
                const canvas = document.createElement("canvas");
                canvas.width = Math.max(1, Math.round(vw * scale));
                canvas.height = Math.max(1, Math.round(vh * scale));
                const ctx = canvas.getContext("2d");
                if (!ctx) {
                    finish(null);
                    return;
                }
                ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
                canvas.toBlob((blob) => finish(blob), "image/jpeg", 0.82);
            } catch {
                finish(null);
            }
        };

        video.onseeked = captureFrame;
        video.onerror = () => finish(null);
        video.src = url;
    });
}

async function uploadFileInChunks(file, params) {
    const totalChunks = Math.max(1, Math.ceil(file.size / CHUNK_SIZE));
    const uploadId = generateUploadId();
    const coverBlob = await extractVideoCover(file);
    let result = [];

    for (let idx = 0; idx < totalChunks; idx++) {
        const start = idx * CHUNK_SIZE;
        const end = Math.min(file.size, start + CHUNK_SIZE);
        const chunkBlob = file.slice(start, end);

        const formData = new FormData();
        formData.append("csrf_token", odoo.csrf_token);
        formData.append("upload_id", uploadId);
        formData.append("chunk_index", String(idx));
        formData.append("total_chunks", String(totalChunks));
        formData.append("filename", file.name || "video.mp4");
        formData.append("mimetype", file.type || "application/octet-stream");
        formData.append(
            "res_model",
            params.model || params.res_model || ""
        );
        formData.append("res_id", String(params.id || params.res_id || 0));
        formData.append("ufile", chunkBlob, file.name || "video.mp4");
        if (idx === totalChunks - 1 && coverBlob) {
            formData.append("cover_ufile", coverBlob, "cover.jpg");
        }

        const response = await fetch("/social_media/upload_video_chunk", {
            method: "POST",
            body: formData,
        });
        if (!response.ok) {
            const text = await response.text();
            throw new Error(`Chunk upload failed (${response.status}): ${text}`);
        }
        const data = await response.json();
        if (data.error) {
            throw new Error(data.error);
        }
        if (idx === totalChunks - 1) {
            result = Array.isArray(data) ? data : [data];
        }
    }
    return result;
}

patch(FileInput.prototype, {
    async uploadFiles(params) {
        const route =
            this.props?.route || params?.route || "/web/binary/upload_attachment";
        if (route !== "/web/binary/upload_attachment") {
            return await super.uploadFiles(...arguments);
        }
        const files = Array.isArray(params.ufile) ? params.ufile : [params.ufile];
        const largeFiles = files.filter((f) => f && f.size > CHUNK_THRESHOLD);
        if (!largeFiles.length) {
            return await super.uploadFiles(...arguments);
        }
        const smallFiles = files.filter((f) => f && f.size <= CHUNK_THRESHOLD);
        const uploaded = [];
        if (smallFiles.length) {
            const smallRes = await super.uploadFiles({
                ...params,
                ufile: smallFiles,
            });
            if (Array.isArray(smallRes)) {
                uploaded.push(...smallRes);
            }
        }
        const chunkParams = {
            ...params,
            model: params.model || params.res_model || this.props?.resModel || "",
            id: params.id || params.res_id || this.props?.resId || 0,
        };
        for (const file of largeFiles) {
            const chunkRes = await uploadFileInChunks(file, chunkParams);
            uploaded.push(...chunkRes);
        }
        return uploaded;
    },
});
