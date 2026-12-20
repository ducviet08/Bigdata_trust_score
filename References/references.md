# Tài liệu tham khảo cho Enterprise Data Trust Scoring

Tài liệu này thống nhất nguồn nghiên cứu và cách vận dụng cho Subject 19. Thiết kế cụ thể nằm ở [hướng phát triển và mô hình chấm điểm](../docs/huong%20phat%20trien%20va%20mo%20hinh%20cham%20diem.md). Công việc được theo dõi trong [task list](../docs/task%20list.md).

## Cách dùng nguồn

Phân biệt kết quả tác giả công bố, phương pháp dự án vận dụng và tham số thử nghiệm của nhóm. Không coi trọng số của dự án là giá trị tối ưu đã được chứng minh. Các PDF đã tải nằm trong thư mục này. Bài báo là nguồn cho lập luận khoa học, repository là nguồn cho thiết kế và thử nghiệm kỹ thuật. Trước khi tái sử dụng mã, kiểm tra giấy phép ở phiên bản cụ thể, ghi nguồn và giữ thông báo bản quyền cần thiết.

## Nguồn cốt lõi

| Nguồn | Giá trị cho dự án | Mã và giới hạn |
|---|---|---|
| Pipino, Lee, Wang, 2002, [Data Quality Assessment](https://doi.org/10.1145/505248.506010), [PDF MIT](https://web.mit.edu/tdqm/www/tdqmpub/PipinoLeeWangCACMApr02.pdf) | Tỷ lệ, min/max, trung bình có trọng số và hàm timeliness. Dùng làm cơ sở chuẩn hóa metric. | Chưa xác minh repo chính thức. Trọng số 9 chiều là lựa chọn của dự án. |
| Batini, Cappiello, Francalanci, Maurino, 2009, [Methodologies for Data Quality Assessment and Improvement](https://doi.org/10.1145/1541880.1541883) | Phân biệt đo, đánh giá và cải thiện. Xác định bối cảnh và chi phí cải thiện. | Chưa xác minh repo chính thức. Đây là khảo sát phương pháp. |
| Aljumaili, Karim, Tretten, 2016, [Metadata-based Data Quality Assessment](https://doi.org/10.1108/VJIKMS-11-2015-0059) | Kết hợp schema, ràng buộc và kiểm tra nội dung. Dùng thiết kế kiểm tra metadata cùng dữ liệu. | Chưa xác minh repo chính thức. Thực nghiệm Northwind có phạm vi hạn chế. |
| Buneman, Khanna, Tan, 2001, [Why and Where: A Characterization of Data Provenance](https://doi.org/10.1007/3-540-44503-X_20), [PDF Edinburgh](https://www.pure.ed.ac.uk/ws/files/16509989/Why_and_Where_A_Characterization_of_Data_Provenance.pdf) | Why và where provenance cho truy vấn. Dùng để thiết kế khả năng truy ngược kết quả. | Chưa xác minh repo chính thức. Bài không đưa công thức Trust Score. |
| Agarwal, 2025, [Enterprise Data Trust Score](https://xlescience.org/index.php/IJASIS/article/view/2173) | Bốn trụ cột governance, lineage, quality, compliance và tổng hợp trọng số. | Chưa xác minh repo chính thức. Chỉ có ví dụ nhỏ, ML và trọng số chưa được kiểm định rộng. Tính lại từ số hiển thị ở Table 1 cho 0,8200; 0,5825; 0,4425. |
| Cai, Zhu, 2015, [The Challenges of Data Quality and Data Quality Assessment in the Big Data Era](https://doi.org/10.5334/dsj-2015-002) | Khung phân cấp theo người dùng. | Chưa xác minh repo chính thức. |
| Mohammed et al., 2024, [The Five Facets of Data Quality Assessment](https://arxiv.org/abs/2403.00526) | Data, source, system, task, human. Biện luận phạm vi đánh giá. | Chưa xác minh repo chính thức. Các facet không đồng nhất với 9 chiều của dự án. |
| Zhou et al., 2024, [A Survey on Data Quality Dimensions and Tools for Machine Learning](https://arxiv.org/abs/2406.19614) | So sánh 17 công cụ và các chiều. | [awesome-dq4ml](https://github.com/haihua0913/awesome-dq4ml) được bài dẫn làm danh mục tài liệu, không phải engine chấm điểm. |
| Schelter et al., 2018, [Automating Large-Scale Data Quality Verification](https://doi.org/10.14778/3229863.3229867) | Ràng buộc khai báo, phép tổng hợp và lưu metric trên Spark. | [Deequ](https://github.com/awslabs/deequ), [Python API](https://github.com/awslabs/python-deequ). Tham khảo kiến trúc; cần Spark để chạy Deequ. |
| Breck et al., 2019, [Data Validation for Machine Learning](https://research.google/pubs/data-validation-for-machine-learning/) | Schema, thống kê, phân phối và training/serving skew. | [TensorFlow Data Validation](https://github.com/tensorflow/data-validation) được dẫn trong bài. Hữu ích khi cần thực nghiệm ML; chưa cần đưa vào đường chạy chính. |
| Tu et al., 2023, [Auto-Validate by-History](https://arxiv.org/abs/2306.02421) | Sinh ràng buộc từ lịch sử thống kê, đánh giá trên 2.000 pipeline. | [Microsoft AVH](https://github.com/microsoft/Auto-Validate-by-History) tự xác nhận là mã AVH và baseline, có giấy phép MIT. Repo đã được lưu trữ chỉ đọc khi kiểm tra. Môi trường tái lập cũ cần kiểm tra trước khi dùng. |
| Martinez-Gil, [Framework to Automatically Determine the Quality of Open Data Catalogs](https://doi.org/10.1016/j.eswa.2025.128379), [arXiv](https://arxiv.org/abs/2307.15464) | Chất lượng catalog, provenance, timeliness và licensing. | [DataQ](https://github.com/jorge-martinez-gil/dataq) được bài dẫn trực tiếp. Hướng tới RDF/DCAT, cần chuyển đổi metadata nếu áp dụng cho bảng. |
| Wang et al., 2020, [A Survey on Trust Evaluation Based on Machine Learning](https://doi.org/10.1145/3408292) | Khảo sát suy luận và ML cho trust trong nhiều bối cảnh. | Chưa xác minh repo chính thức. Không cung cấp công thức tối ưu cho 9 chiều. |
| Gama et al., 2014, [A Survey on Concept Drift Adaptation](https://doi.org/10.1145/2523813) | Phân biệt thay đổi theo thời gian và thích nghi mô hình. | Chưa xác minh repo chính thức. Drift không tự động chứng minh suy giảm chất lượng. |
| Lundberg, Lee, 2017, [A Unified Approach to Interpreting Model Predictions](https://arxiv.org/abs/1705.07874) | SHAP giải thích dự đoán mô hình. | [SHAP](https://github.com/shap/shap) là thư viện tham khảo. Chỉ dùng khi có mô hình dự đoán đã đánh giá. |

## Nguồn bổ trợ và giới hạn

- [Prat và Madnick, 2008](https://dspace.mit.edu/entities/publication/a934ff5d-b99e-4ff6-bd19-ebea957ab8a4) nghiên cứu believability từ provenance. [Stoldt và Weber, 2021](https://dblp.org/rec/conf/icse-seh/StoldtW21) dùng suy luận fuzzy theo bối cảnh lâm sàng. [Byabazaire et al., 2022](https://doi.org/10.1109/JSEN.2022.3203853) đánh giá trust qua vòng đời IoT. [Badia, 2012](https://dblp.org/rec/conf/isi/Badia12) bàn trustability của nguồn. [Tian et al., 2018](https://doi.org/10.1109/ICCCBDA.2018.8386521) áp dụng provenance cho giám sát điện. Thông tin IEEE được đối chiếu qua thư mục hoặc bản tác giả, quyền truy cập toàn văn có thể hạn chế.
- [W3C PROV](https://www.w3.org/TR/prov-overview/) và [OpenLineage](https://openlineage.io/docs/spec/object-model/) giúp biểu diễn thực thể, hoạt động, job, run và dataset. Bắt đầu ở cấp bảng và phiên bản.
- [Qlik Trust Score](https://help.qlik.com/en-US/cloud-services/Subsystems/Hub/Content/Sense_Hub/DataIntegration/DataProducts/Qlik-Trust-score.htm) là ví dụ công nghiệp về trọng số và tổng hợp điểm. Chiều của Qlik khác bộ 9 chiều.
- [Great Expectations](https://github.com/fivetran/great_expectations) tham khảo cấu trúc expectation. [Evidently](https://github.com/evidentlyai/evidently) tham khảo báo cáo drift. [DataHub](https://github.com/datahub-project/datahub) và [OpenMetadata](https://github.com/open-metadata/OpenMetadata) tham khảo tổ chức catalog. Các repo này không được coi là mã đi kèm các bài trên.
- Các repo cá nhân đã nêu trong trao đổi trước chỉ có mô tả hoặc không truy cập trực tiếp được. Chưa dùng chúng làm căn cứ thuật toán.

## Quyết định tích hợp

Ưu tiên tự triển khai quy tắc khai báo trên DuckDB hiện có. Đối chiếu kết quả với Deequ trên cùng dữ liệu khi cần chứng minh quy mô. Dùng AVH làm nguồn phương pháp cho lịch sử metric và DataQ làm tham khảo metadata. Không tích hợp nguyên nền tảng catalog vào Workspace ở giai đoạn đầu. Mọi đoạn mã tái sử dụng phải ghi phiên bản, giấy phép và kiểm thử đối chiếu.


## Bản tổng hợp do nhóm cung cấp

Tài liệu Tong_hop_nghien_cuu_Data_Trust_Scoring.docx tổng hợp Pipino, Batini, Aljumaili, Buneman, Wang và Agarwal. Dùng để đối chiếu công thức và ví dụ. Các công thức lineage, trọng số và mức phạt do dự án đề xuất cần được kiểm định. Khi trích dẫn học thuật, ưu tiên bài gốc và ghi rõ phần dự án tự thiết kế.
