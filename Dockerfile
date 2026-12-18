FROM python:3.12-slim
WORKDIR /app
COPY owner_watch.py config.example.json ./
ENV HOST=0.0.0.0 PORT=8765 DATA_DIR=/data TZ=Asia/Seoul
RUN mkdir -p /data
EXPOSE 8765
CMD ["python", "owner_watch.py", "--no-browser"]
