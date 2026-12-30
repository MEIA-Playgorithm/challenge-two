import { Link } from "react-router-dom";
import { Empty } from "../components/ui";

export function NotFoundView() {
  return (
    <div className="page">
      <Empty title="This page does not exist" action={<Link className="btn primary" to="/">Go to the first page</Link>}>
        Check the address, or go to the first page and see your next game.
      </Empty>
    </div>
  );
}
