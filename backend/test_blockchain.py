import copy
from blockchain import blockchain, Blockchain

test_blockchain = Blockchain.__new__(Blockchain)
test_blockchain.chain = copy.deepcopy(blockchain.chain)

if len(test_blockchain.chain) > 1:
    test_blockchain.chain[1]["data"]["event"] = "Tampered Record"

    print("Original Blockchain Integrity:", blockchain.verify_chain())
    print("Tampered Blockchain Integrity:", test_blockchain.verify_chain())
else:
    print("Not enough blocks for tampering test")