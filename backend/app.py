from flask import Flask, render_template, request, jsonify, send_from_directory
from db_connection import get_connection
from blockchain import blockchain
import os
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from transformers import CLIPProcessor, CLIPModel
from PIL import Image
import torch
clip_model = CLIPModel.from_pretrained("openai/clip-vit-base-patch32")
clip_processor = CLIPProcessor.from_pretrained("openai/clip-vit-base-patch32")
UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app = Flask(__name__, template_folder="../frontend")
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
def calculate_image_similarity(lost_photo, found_photo):
    try:
        lost_path = os.path.join(
            app.config["UPLOAD_FOLDER"],
            os.path.basename(lost_photo)
        )

        found_path = os.path.join(
            app.config["UPLOAD_FOLDER"],
            os.path.basename(found_photo)
        )

        with Image.open(lost_path) as img1:
            img1 = img1.convert("RGB")

        with Image.open(found_path) as img2:
            img2 = img2.convert("RGB")

        inputs = clip_processor(
            images=[img1, img2],
            return_tensors="pt"
        )

        with torch.no_grad():
            outputs = clip_model.vision_model(
                pixel_values=inputs["pixel_values"]
            )

            features = outputs.pooler_output

            features = clip_model.visual_projection(features)

            features = features / features.norm(
                p=2, dim=-1, keepdim=True
            )

        similarity = torch.sum(
            features[0] * features[1]
        ).item()

        return round(max(0, similarity) * 100, 2)

    except Exception as e:
        print("Image matching error:", e)
        return None
@app.route("/")
def home():
    return render_template("SmartFind_UI/index.html")

@app.route("/lost")
def lost_page():
    return render_template("SmartFind_UI/lost.html")

@app.route("/found")
def found_page():
    return render_template("SmartFind_UI/found.html")

@app.route("/forms")
def forms_page():
    return render_template("index.html")

@app.route("/report-lost", methods=["POST"])
def report_lost():

    item_name = request.form.get("item_name")
    category = request.form.get("category")
    location = request.form.get("location")
    item_date = request.form.get("item_date")
    description = request.form.get("description")

    photo = request.files.get("photo")
    photo_name = photo.filename if photo else None

    if photo and photo.filename:
        photo.save(os.path.join(app.config["UPLOAD_FOLDER"], photo.filename))
    connection = get_connection()
    cursor = connection.cursor()

    query = """
    INSERT INTO lost_items
    (item_name, category, location, item_date, description, photo)
    VALUES (%s, %s, %s, %s, %s, %s)
    """

    values = (item_name, category, location, item_date, description, photo_name)

    cursor.execute(query, values)
    connection.commit()
    blockchain.add_record({
        "event": "Lost Item Report",
        "item_name": item_name,
        "category": category,
        "location": location,
        "date": str(item_date),
        "photo": photo_name
    })

    cursor.close()
    connection.close()

    return "<h2>Lost Item Saved Successfully in Database!</h2>"
@app.route("/report-found", methods=["POST"])
def report_found():

    item_name = request.form.get("item_name")
    category = request.form.get("category")
    location = request.form.get("location")
    item_date = request.form.get("item_date")
    description = request.form.get("description")

    photo = request.files.get("photo")
    photo_name = photo.filename if photo else None

    if photo and photo.filename:
        photo.save(os.path.join(app.config["UPLOAD_FOLDER"], photo.filename))

    connection = get_connection()
    cursor = connection.cursor()

    query = """
    INSERT INTO found_items
    (item_name, category, location, item_date, description, photo)
    VALUES (%s, %s, %s, %s, %s, %s)
    """

    values = (item_name, category, location, item_date, description, photo_name)

    cursor.execute(query, values)
    connection.commit()
    blockchain.add_record({
    "event": "Found Item Report",
    "item_name": item_name,
    "category": category,
    "location": location,
    "date": str(item_date),
    "photo": photo_name
})

    cursor.close()
    connection.close()

    return "<h2>Found Item Saved Successfully in Database!</h2>"
@app.route("/match-items")
def match_items():

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    query = """
    SELECT
        found_items.id AS found_item_id,
        lost_items.item_name AS lost_item,
        found_items.item_name AS found_item,

        lost_items.category AS lost_category,
        found_items.category AS found_category,

        lost_items.location AS lost_location,
        found_items.location AS found_location,

        lost_items.description AS lost_description,
        found_items.description AS found_description,

        lost_items.item_date AS lost_date,
        found_items.item_date AS found_date,

        lost_items.photo AS lost_photo,
        found_items.photo AS found_photo,

        (
            CASE WHEN LOWER(TRIM(lost_items.item_name)) =
            LOWER(TRIM(found_items.item_name)) THEN 4 ELSE 0 END
            +
            CASE WHEN LOWER(TRIM(lost_items.category)) =
            LOWER(TRIM(found_items.category)) THEN 3 ELSE 0 END
            +
            CASE WHEN LOWER(TRIM(lost_items.location)) =
            LOWER(TRIM(found_items.location)) THEN 2 ELSE 0 END
            +
            CASE WHEN ABS(DATEDIFF(lost_items.item_date,
            found_items.item_date)) <= 7 THEN 1 ELSE 0 END
        ) AS match_score

    FROM lost_items
    JOIN found_items
    ON LOWER(TRIM(lost_items.category)) =
       LOWER(TRIM(found_items.category))
    OR LOWER(TRIM(lost_items.item_name)) =
       LOWER(TRIM(found_items.item_name))

    ORDER BY match_score DESC
    """

    cursor.execute(query)
    matches = cursor.fetchall()


    if matches:
        texts = []

        for item in matches:
            lost_text = (
                str(item["lost_item"]) + " " +
                str(item["lost_category"]) + " " +
                str(item["lost_location"]) + " " +
                str(item["lost_description"])
            )

            found_text = (
                str(item["found_item"]) + " " +
                str(item["found_category"]) + " " +
                str(item["found_location"]) + " " +
                str(item["found_description"])
            )

            texts.append(lost_text)
            texts.append(found_text)

        vectorizer = TfidfVectorizer()
        vectors = vectorizer.fit_transform(texts)

        for i, item in enumerate(matches):
           similarity = cosine_similarity(
                vectors[i * 2],
                vectors[i * 2 + 1]
            )[0][0]

           item["ai_score"] = round(similarity * 100, 2)

           item["image_score"] = calculate_image_similarity(
                item["lost_photo"],
                item["found_photo"]
           )

           if item["image_score"] is not None:
                item["combined_score"] = round(
                    (item["ai_score"] * 0.5) +
                    (item["image_score"] * 0.5), 2
                )
           else:
               item["combined_score"] = item["ai_score"]
    else:
        matches = []

    cursor.close()
    connection.close()

    return render_template("matches.html", matches=matches)
@app.route("/uploads/<filename>")
def uploaded_file(filename):
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)
@app.route("/claim-item", methods=["POST"])
def claim_item():
    item_id = request.form.get("item_id")
    owner_name = request.form.get("owner_name")
    proof = request.form.get("proof")

    if not item_id or not owner_name or not proof:
        return "Please fill all fields", 400

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS ownership_claims (
            id INT AUTO_INCREMENT PRIMARY KEY,
            item_id INT NOT NULL,
            owner_name VARCHAR(100) NOT NULL,
            proof TEXT NOT NULL,
            status VARCHAR(30) DEFAULT 'Pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        INSERT INTO ownership_claims
        (item_id, owner_name, proof)
        VALUES (%s, %s, %s)
    """, (item_id, owner_name, proof))

    conn.commit()
    cursor.close()
    conn.close()

    return "Ownership claim submitted successfully. Verification is pending."
@app.route("/admin/claims")
def admin_claims():
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute("SELECT * FROM ownership_claims ORDER BY created_at DESC")
    claims = cursor.fetchall()

    cursor.close()
    connection.close()

    return jsonify(claims)


@app.route("/admin/update-claim", methods=["POST"])
def update_claim():
    claim_id = request.form.get("claim_id")
    status = request.form.get("status")

    if status not in ["Approved", "Rejected"]:
        return "Invalid status", 400

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        "UPDATE ownership_claims SET status=%s WHERE id=%s",
        (status, claim_id)
    )

    connection.commit()
    cursor.close()
    connection.close()

    return "Claim status updated successfully"
@app.route("/blockchain")
def view_blockchain():
    return render_template(
        "blockchain.html",
        chain=blockchain.chain,
        is_valid=blockchain.verify_chain()
    )
@app.route("/admin")
def admin_page():
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute("SELECT * FROM ownership_claims ORDER BY created_at DESC")
    claims = cursor.fetchall()

    cursor.close()
    connection.close()

    return render_template("admin.html", claims=claims)
if __name__ == "__main__":
    app.run(debug=True)