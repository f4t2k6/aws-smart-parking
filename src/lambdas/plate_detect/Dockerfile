FROM public.ecr.aws/lambda/python:3.14

COPY requirements.txt .
RUN pip install --no-cache-dir --only-binary=:all: -r requirements.txt

COPY app.py detector.py ./
COPY model/ model/

CMD ["app.lambda_handler"]
