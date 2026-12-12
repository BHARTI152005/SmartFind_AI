import hashlib
import json
import os
from datetime import datetime

BLOCKCHAIN_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "blockchain.json"
)


class Blockchain:

    def __init__(self):
        self.chain = []
        self.load_chain()

        if not self.chain:
            self.create_block(
                {"message": "SmartFind AI Blockchain Started"},
                "0"
            )

    def calculate_hash(self, block):
        block_string = json.dumps(
            block,
            sort_keys=True
        ).encode()

        return hashlib.sha256(block_string).hexdigest()

    def create_block(self, data, previous_hash):
        block = {
            "index": len(self.chain) + 1,
            "timestamp": datetime.now().isoformat(),
            "data": data,
            "previous_hash": previous_hash
        }

        block["hash"] = self.calculate_hash(block)

        self.chain.append(block)
        self.save_chain()

        return block

    def add_record(self, data):
        previous_hash = self.chain[-1]["hash"]

        return self.create_block(
            data,
            previous_hash
        )

    def save_chain(self):
        with open(BLOCKCHAIN_FILE, "w") as file:
            json.dump(self.chain, file, indent=4)

    def load_chain(self):
        if os.path.exists(BLOCKCHAIN_FILE):
            with open(BLOCKCHAIN_FILE, "r") as file:
                self.chain = json.load(file)

    def verify_chain(self):
        for i, block in enumerate(self.chain):

            original_hash = block["hash"]

            block_copy = block.copy()
            del block_copy["hash"]

            if original_hash != self.calculate_hash(block_copy):
                return False

            if i > 0:
                if block["previous_hash"] != self.chain[i - 1]["hash"]:
                    return False

        return True

blockchain = Blockchain()
if __name__ == "__main__":
    print("Blockchain integrity:", blockchain.verify_chain())
    print("Blockchain records:", len(blockchain.chain))
