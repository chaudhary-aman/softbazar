
import tarfile
import gzip
import json
import csv
import os
import urllib.request

# Files and folders
ARCHIVE = "abo-listings.tar"
CSV_FILE = "images.csv"

IMAGE_FOLDER = "../../media/product_images/abo_seed"
OUTPUT_FILE = "selected_products.json"

TARGET = 1000
IMAGES_PER_PRODUCT = 3

os.makedirs(IMAGE_FOLDER, exist_ok=True)

# 1. Load image ID -> image path mapping
image_lookup = {}

with open(CSV_FILE, "r", encoding="utf-8") as file:
    reader = csv.DictReader(file)

    for row in reader:
        image_lookup[row["image_id"]] = row["path"]

print("Image metadata loaded.")

# 2. Open the product archive
archive = tarfile.open(ARCHIVE, "r")

selected = []
seen_products = set()

product_files = sorted(
    name for name in archive.getnames()
    if name.startswith("listings/metadata/listings_")
    and name.endswith(".json.gz")
)

# 3. Process all product files
for filename in product_files:

    if len(selected) >= TARGET:
        break

    compressed_file = archive.extractfile(filename)

    with gzip.GzipFile(fileobj=compressed_file) as file:

        for line in file:

            if len(selected) >= TARGET:
                break

            product = json.loads(line)

            # Avoid duplicate products
            product_key = (
                product.get("item_id"),
                product.get("domain_name")
            )

            if product_key in seen_products:
                continue

            # Find an English product name
            names = product.get("item_name", [])

            name = next(
                (
                    item["value"]
                    for item in names
                    if item.get("language_tag", "").startswith("en_")
                ),
                None
            )

            if not name:
                continue

            # Collect image IDs
            image_ids = []

            main_image = product.get("main_image_id")

            if main_image:
                image_ids.append(main_image)

            image_ids.extend(product.get("other_image_id", []))

            # Keep only IDs available in images.csv
            valid_images = list(dict.fromkeys(
                image_id for image_id in image_ids
                if image_id in image_lookup
            ))

            if len(valid_images) < IMAGES_PER_PRODUCT:
                continue

            # 4. Download three images
            downloaded = []
            failed = False

            for index, image_id in enumerate(
                valid_images[:IMAGES_PER_PRODUCT], start=1
            ):

                image_path = image_lookup[image_id]

                extension = os.path.splitext(image_path)[1] or ".jpg"

                image_name = (
                    f"{product['item_id']}_{index}{extension}"
                )

                local_path = os.path.join(
                    IMAGE_FOLDER, image_name
                )

                url = (
                    "https://amazon-berkeley-objects.s3.us-east-1."
                    f"amazonaws.com/images/small/{image_path}"
                )

                try:
                    if not os.path.exists(local_path):
                        request = urllib.request.Request(
                            url,
                            headers={"User-Agent": "SoftBazar/1.0"}
                        )

                        with urllib.request.urlopen(
                            request, timeout=30
                        ) as response:

                            with open(local_path, "wb") as output:
                                output.write(response.read())

                    downloaded.append(
                        "product_images/abo_seed/" + image_name
                    )

                except Exception as error:
                    print("Download failed:", image_id, error)
                    failed = True
                    break

            # Only keep products with all three downloaded images
            if failed:
                for image in downloaded:
                    path = os.path.join(
                        "../../media", image
                    )
                    if os.path.exists(path):
                        os.remove(path)
                continue

            product_type = product.get("product_type", [])

            category_name = (
                product_type[0].get("value", "OTHER")
                if product_type else "OTHER"
            )

            selected.append({
                "item_id": product["item_id"],
                "name": name,
                "category": category_name,
                "images": downloaded,
                "domain_name": product.get("domain_name", "")
            })

            seen_products.add(product_key)

            if len(selected) % 25 == 0:
                print("Products downloaded:", len(selected))

# 5. Save selected products
archive.close()

with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
    json.dump(selected, file, indent=2, ensure_ascii=False)

print("\nFinished!")
print("Products selected:", len(selected))
print("Images downloaded:", len(selected) * IMAGES_PER_PRODUCT)
print("Product data saved to:", OUTPUT_FILE)
