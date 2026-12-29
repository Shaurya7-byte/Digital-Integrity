# MiniLM attribution and conversion

The pretrained model is [sentence-transformers/all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) from the Sentence Transformers team. The model card marks it Apache-2.0. A copy of the license is included in LICENSE.txt in this directory. The authors of the original model have not reviewed this application.

The downloaded files were verified against the [model repository at revision 1110a243fdf4706b3f48f1d95db1a4f5529b4d41](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/1110a243fdf4706b3f48f1d95db1a4f5529b4d41). The original vocab.txt is included unchanged.

For this educational project, the embedding and encoder weights have been extracted from the source model.safetensors file and converted from FP32 to compressed FP16 arrays in encoder.npz. The unused pooler and static position indices are omitted. There was no training on user submissions. The NumPy inference code and English WordPiece implementation are local adaptations for the project. They require neither PyTorch nor a hosted inference API.

| File | SHA-256 |
| --- | --- |
| Original model.safetensors | 53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db |
| vocab.txt | 07eced375cec144d27c900241f3e339478dec958f92fddbc551f295c992038a3 |
| Converted encoder.npz | d25bb67927301e38c7dbae7c35fe8297f3410734df807d4c7b2964affdcb3ee5 |
