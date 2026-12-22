FROM python:3.12-slim
WORKDIR /app
COPY idlewise idlewise
COPY assets assets
EXPOSE 8000
CMD ["python","-m","idlewise.api","--host","0.0.0.0"]
