# 3. One pass over the files for week and month

Date: 2024-06-11

The first `week` made seven daily reports and added them up. Each daily report opens the files around its day, so most
files were read twice, and the web files have the orders of all branches. With 11 branches the Monday run took minutes.

Now `week` and `month` read the files of their whole range once and then share out what they found.

`daily` is as it was. It is the report that branches look at closely, and it lists each order.
